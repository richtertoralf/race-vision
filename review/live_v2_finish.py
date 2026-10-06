"""Test-only causal finish-window selection; no athlete or BIB-presence classifier."""
from collections import defaultdict, deque

from racevision.bib import crop_box
from racevision.bib_flow import BibFlow, cut_off
from racevision.moments import TrackMoment, encode_pixels
from racevision.scene import Line, Zone, line_crossing
from racevision.scheduler import Job

LINE = Line('ziellinie', (455, 426), (968, 456))
CORRIDOR = Zone('finish_capture', ((800, 200), (1110, 200), (900, 600), (80, 600)))


class FinishWindowFlow(BibFlow):
    """Buffer pre-crossing pictures and submit only the crossing -3/+2 s window.

    All observed persons remain in attribution geometry. Crops become jobs
    only once a forward crossing is observed; known_at is never backdated.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._previous = {}
        self._buffer = defaultdict(deque)
        self._sampled = {}
        self._crossed = {}
        self._selected = defaultdict(int)
        self._used = defaultdict(int)
        self._submitted = set()
        self.selection_log = None
        self.scheduler.per_track = 15
        original_next = self.scheduler.next

        def next_job(now):
            while True:
                job = original_next(now)
                if job is None:
                    return None
                track = job.moment.track_id
                if self._used[track] >= 15:
                    self.scheduler.skip(job, 'track_read_budget')
                    continue
                self._used[track] += 1
                if self._used[track] == 15:
                    self.scheduler.cancel_track(track, 'track_read_budget')
                return job
        self.scheduler.next = next_job

    @staticmethod
    def eligible(box, frame):
        """Full-box proxy, not proof of visible anatomical landmarks."""
        x1, y1, x2, y2 = box
        w, h = x2-x1, y2-y1
        return (w > 0 and h/w >= 1.2 and y1 > .01*frame.height
                and y2 < .99*frame.height and x1 > .005*frame.width
                and x2 < .995*frame.width
                and CORRIDOR.contains(((x1+x2)/2, y2)))

    def _submit(self, moment, now):
        track = moment.track_id
        if moment.moment_id in self._submitted or self._selected[track] >= 15:
            return False
        self._submitted.add(moment.moment_id)
        self._selected[track] += 1
        self.base_moments += 1
        self.scheduler.submit(Job(moment, 'base', now))
        return True

    def capture(self, t, persons, image=None, captured_at=None):
        now = t if captured_at is None else captured_at
        boxes = tuple((track, box) for track, box, _ in persons)
        secured = []
        submitted = []
        decisions = []
        for track, bbox, frame in persons:
            if frame.width != 1280 or frame.height != 720:
                raise ValueError('finish geometry requires the registered 1280x720 source')
            eligible = self.eligible(bbox, frame)
            previous = self._previous.get(track)
            self._previous[track] = (t, bbox, eligible)
            if eligible and previous and previous[2] and 0 < t-previous[0] <= 1.5:
                event = line_crossing(LINE, (previous[0], previous[1]), (t, bbox))
                if event and event['direction'] == 1:
                    self._crossed.setdefault(track, event['media_time'])
            crossed = self._crossed.get(track)
            if crossed is not None:
                for earlier in self._buffer.pop(track, ()):
                    if crossed-3 <= earlier.media_time <= crossed+2 and self._submit(earlier, now):
                        submitted.append(earlier)
            reason = 'outside_or_incomplete'
            if eligible:
                if crossed is not None and t > crossed+2:
                    reason = 'window_closed'
                elif self._selected[track] >= 15:
                    reason = 'track_read_budget'
                elif t-self._sampled.get(track, float('-inf')) < 1/3-1e-6:
                    reason = 'cadence'
                else:
                    box = crop_box(bbox, frame.width, frame.height, self.crop_config)
                    if box is not None:
                        self._sampled[track] = t
                        pixels = None
                        if image is not None:
                            x1,y1,x2,y2 = box
                            pixels = encode_pixels(image[y1:y2,x1:x2])
                        moment = TrackMoment(f'{track}@{t:.3f}', frame, track, tuple(bbox),
                            tuple(box), boxes, now, 'base',
                            {'height_px': bbox[3]-bbox[1], 'cut_off': cut_off(bbox,frame.width,frame.height)},
                            pixels=pixels)
                        secured.append(moment)
                        if crossed is None:
                            stock = self._buffer[track]
                            stock.append(moment)
                            while stock and (stock[0].media_time < t-3 or len(stock)>9):
                                stock.popleft()
                            reason = 'buffered_before_crossing'
                        else:
                            if crossed-3 <= t <= crossed+2:
                                if self._submit(moment, now):
                                    submitted.append(moment)
                            reason = 'window_selected'
            decisions.append({'track_id': track, 'reason': reason,
                'crossing_media_time': crossed, 'selected_images': self._selected[track],
                'started_attempts': self._used[track]})
        # A stationary non-crossing person cannot keep an unbounded crop history.
        for track, stock in list(self._buffer.items()):
            while stock and stock[0].media_time < t-3:
                stock.popleft()
            if not stock:
                del self._buffer[track]
        if self.selection_log:
            self.selection_log(t, now, decisions)
        # Buffered pictures must not wake the OCR worker before crossing.
        return submitted

    def apply(self, job, attempt, finish):
        # There is no reserve/follow-up path; each selected picture is one base job.
        return super().apply(job, attempt, finish)

    def forget(self, track_id, now=None):
        super().forget(track_id, now)
        for table in (self._previous,self._buffer,self._sampled,self._crossed,self._selected,self._used):
            table.pop(track_id,None)
        prefix = f'{track_id}@'
        self._submitted = {key for key in self._submitted if not key.startswith(prefix)}
