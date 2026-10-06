"""Secured moments and the scheduler (racevision/moments.py, racevision/scheduler.py)."""

import unittest

from .context import FrameContext
from .moments import CapturePolicy, MomentStore, TrackMoment
from .scene import Zone
from .scheduler import Job, Scheduler


def moment(track, t, purpose="reserve"):
    return TrackMoment(f"{track}@{t:.3f}", FrameContext(None, t, 0, None, 1280, 720), track,
                       (0, 0, 50, 200), (0, 0, 60, 220), ((track, (0, 0, 50, 200)),), t, purpose)


class TestCapturePolicy(unittest.TestCase):
    def test_base_then_reserve_in_near_range(self):
        policy = CapturePolicy(near_zone=Zone("near", ((0, 0), (1000, 0), (1000, 1000), (0, 1000))))
        big = (100, 100, 180, 400)            # 300 px, foot point inside the zone
        self.assertEqual(policy.purpose(1, 0.0, big), "base")
        self.assertEqual(policy.purpose(1, 0.1, big), "reserve")        # too soon for base, near range
        self.assertEqual(policy.purpose(1, 0.6, (120, 100, 200, 400)), "reserve")   # unchanged view
        self.assertEqual(policy.purpose(1, 0.7, (100, 200, 180, 520)), "base")      # moved
        self.assertIsNone(policy.purpose(2, 0.0, (100, 100, 120, 150)))            # too small for anything

    def test_outside_the_zone_no_reserve(self):
        policy = CapturePolicy(near_zone=Zone("near", ((0, 0), (10, 0), (10, 10), (0, 10))))
        policy.purpose(1, 0.0, (100, 100, 180, 400))
        self.assertIsNone(policy.purpose(1, 0.1, (100, 100, 180, 400)))


class TestMomentStore(unittest.TestCase):
    def test_bound_take_and_release_are_counted(self):
        store = MomentStore(reserve_per_track=3, retention=10.0)
        for i in range(5):
            store.add(moment(1, float(i)))
        self.assertEqual((store.held, store.evicted), (3, 2))              # 0 and 1 evicted
        taken = store.take_around(1, 3.0, 0.5)
        self.assertEqual([m.media_time for m in taken], [3.0])
        self.assertEqual(store.take_around(1, 3.0, 0.5), [])                # never handed out twice
        store.release_older_than(15.0)                                       # 2 and 4 older than 5
        self.assertEqual((store.held, store.released, store.taken), (0, 2, 1))


class TestScheduler(unittest.TestCase):
    def test_pending_tracks_deduplicates_kinds_and_excludes_finished_jobs(self):
        scheduler = Scheduler()
        first = Job(moment(1, 1.0), "base", 1.0)
        scheduler.submit(first)
        scheduler.submit(Job(moment(1, 2.0), "follow_up", 2.0))
        scheduler.submit(Job(moment(2, 3.0), "base", 3.0))
        self.assertEqual(scheduler.snapshot(4.0)["pending_tracks"], 2)
        scheduler._finish(first, "cancelled", "test")
        self.assertEqual(scheduler.snapshot(4.0)["pending_tracks"], 2)
        for job in scheduler._live():
            scheduler._finish(job, "cancelled", "test")
        self.assertEqual(scheduler.snapshot(4.0)["pending_tracks"], 0)

    def test_base_before_follow_up_then_oldest_first(self):
        s = Scheduler()
        s.submit(Job(moment(1, 5.0), "follow_up", 5.0))
        s.submit(Job(moment(2, 7.0), "base", 7.0))
        s.submit(Job(moment(3, 6.0), "base", 7.0))
        order = [s.next(8.0).moment.track_id for _ in range(3)]
        self.assertEqual(order, [3, 2, 1])

    def test_outcomes_are_distinct_and_counted_once(self):
        s = Scheduler(max_pending=3, stale_after=10.0)
        old = Job(moment(1, 0.0), "base", 0.0)
        s.submit(old)
        s.submit(Job(moment(2, 15.0), "base", 15.0))
        s.submit(Job(moment(3, 1.0), "follow_up", 1.0))
        s.submit(Job(moment(4, 3.0), "follow_up", 3.0))                   # over the bound: oldest follow-up drops
        self.assertEqual(s.outcomes["dropped"], 1)
        self.assertEqual(s.cancel_track(4, "plausible", kinds=("follow_up",)), 1)
        job = s.next(20.0)                                                   # base job at 0.0 is stale now
        self.assertEqual(job.moment.track_id, 2)
        self.assertEqual(s.outcomes["skipped"], 1)
        self.assertEqual(old.outcome, "skipped")
        s.complete(job, 20.5, had_evidence=False)
        self.assertEqual(job.outcome, "no_hit")
        self.assertEqual(sorted(s.outcomes), ["cancelled", "dropped", "no_hit", "skipped"])
        self.assertEqual(sum(s.outcomes.values()), len(s.finished))

    def test_cancel_can_spare_base_work(self):
        s = Scheduler()
        s.submit(Job(moment(1, 1.0), "base", 1.0))
        s.submit(Job(moment(1, 1.1), "follow_up", 1.1))
        s.cancel_track(1, "plausible", kinds=("follow_up",))
        self.assertEqual(s.next(2.0).kind, "base")
        self.assertIsNone(s.next(2.0))

    def test_per_track_keeps_the_most_promising_views(self):
        def base(track, t, height):
            m = moment(track, t, "base")
            m.quality["height_px"] = height
            return Job(m, "base", t)

        s = Scheduler(per_track=2, order="promise")
        far, nearer, near = base(1, 1.0, 100.0), base(1, 2.0, 150.0), base(1, 3.0, 220.0)
        for job in (far, nearer, near, base(2, 3.5, 120.0)):
            s.submit(job)
        self.assertEqual((far.outcome, far.reason), ("dropped", "superseded"))    # replaced by a larger view
        smaller = base(1, 4.0, 130.0)
        s.submit(smaller)                                                       # less promising than both waiting
        self.assertEqual((smaller.outcome, smaller.reason), ("dropped", "superseded"))
        order = [(j.moment.track_id, j.moment.media_time) for j in iter(lambda: s.next(5.0), None)]
        self.assertEqual(order, [(1, 3.0), (1, 2.0), (2, 3.5)])                 # most promising first
        self.assertEqual(sum(s.outcomes.values()), len(s.finished))

    def test_promise_order_still_expires_unpromising_jobs(self):
        s = Scheduler(stale_after=60.0, per_track=2, order="promise")
        small = Job(moment(1, 0.0, "base"), "base", 0.0)                       # no height: least promising
        s.submit(small)
        for i in range(3):
            big = moment(2 + i, 50.0 + i, "base")
            big.quality["height_px"] = 300.0
            s.submit(Job(big, "base", 50.0 + i))
        self.assertEqual(s.next(61.0).moment.track_id, 2)
        self.assertEqual((small.outcome, small.reason), ("skipped", "stale"))  # left the queue although never first
        self.assertEqual(s.snapshot(61.0)["pending"]["base"], 2)

    def test_default_order_is_unchanged(self):
        with self.assertRaises(ValueError):
            Scheduler(order="newest")
        s = Scheduler()
        self.assertEqual((s.per_track, s.order), (None, "media_time"))

    def test_snapshot_reports_backlog_and_margin(self):
        s = Scheduler()
        s.submit(Job(moment(1, 100.0), "base", 100.0))
        snap = s.snapshot(106.0, delays=(15.0,))
        self.assertEqual(snap["pending"], {"base": 1, "follow_up": 0})
        self.assertEqual(snap["backlog_s"]["base"], 6.0)
        self.assertEqual(snap["deadline_margin_s"], {"15": 9.0})


if __name__ == "__main__":
    unittest.main()
