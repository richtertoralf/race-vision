"""Kommandozeile fuer den Personen-Tracker.

    python3 -m racevision \\
      --input crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \\
      --output debug/crosslauf-tracked.mp4

Der Lauf hat zwei Durchgaenge. Im ersten wird erkannt, verfolgt und bewertet;
im zweiten wird das Debugvideo gezeichnet. Dieser Offline-Aufrufer bewertet
die Rolle am Trackende; fuer das Debugvideo verwendet er in jedem Bild diese
abschliessende Einschaetzung. Die Rollenberechnung selbst akzeptiert auch
eine Teilhistorie. Dekodieren kostet rund ein halbes Prozent der
Laufzeit, der zweite Durchgang faellt also nicht ins Gewicht.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from uuid import uuid4

from .context import SourceContext
from .dedup import DedupConfig
from .detection import DEFAULT_MODEL, PersonDetector
from .draw import draw_tracks
from .observation import ObservationWriter
from .pipeline import TrackingPipeline
from .roles import ALL_ROLES, RoleConfig
from .summary import SummaryWriter
from .tracking import ByteTrackConfig, ByteTracker, ConfirmationConfig
from .video import FrameReader, FrameWriter, VideoError, measure_frame_intervals, probe_video


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m racevision",
        description=(
            "Erkennt Personen in einer Videodatei, verfolgt sie ueber die Zeit "
            "und schaetzt fuer jeden abgeschlossenen Track eine Rolle ein. "
            "Schreibt auf Wunsch ein annotiertes Debugvideo, eine "
            "Beobachtungsdatei und Track-Zusammenfassungen."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    io_group = parser.add_argument_group("Ein- und Ausgabe")
    io_group.add_argument("--input", required=True, help="Eingabevideo")
    io_group.add_argument("--source-id", help="Quellenkennung (Standard: absoluter Eingabepfad)")
    io_group.add_argument("--run-id", help="Laufkennung (Standard: neue UUID)")
    io_group.add_argument(
        "--output", default=None,
        help="annotiertes Debugvideo (fehlt es, wird keins geschrieben)",
    )
    io_group.add_argument(
        "--observations", default=None,
        help="Beobachtungen als JSON Lines (Standard: neben --output als .jsonl)",
    )
    io_group.add_argument(
        "--summaries", default=None,
        help="Track-Zusammenfassungen als JSON Lines "
             "(Standard: neben --output als .tracks.jsonl)",
    )
    io_group.add_argument(
        "--start", type=float, default=0.0, help="Startzeit im Video in Sekunden"
    )
    io_group.add_argument(
        "--duration", type=float, default=None,
        help="zu verarbeitende Laenge in Sekunden (Standard: bis zum Ende)",
    )

    det_group = parser.add_argument_group("Detektion")
    det_group.add_argument(
        "--detection-fps", "--fps", dest="detection_fps", type=float, default=10.0,
        help="Auswertefrequenz in Hertz, unabhaengig von der Quellbildrate "
             "(0 = jedes dekodierte Bild)",
    )
    det_group.add_argument(
        "--model", default=DEFAULT_MODEL, help="RT-DETRv2-Modell (Apache-2.0)"
    )
    det_group.add_argument(
        "--confidence", type=float, default=0.25,
        help="unterste Detection-Confidence, die den Tracker erreicht",
    )
    det_group.add_argument(
        "--input-size", type=int, default=640, help="Kantenlaenge des Modelleingangs"
    )
    det_group.add_argument("--device", default="cpu", help="cpu oder cuda")
    det_group.add_argument(
        "--batch-size", type=int, default=1, help="Bilder je Modellaufruf"
    )
    det_group.add_argument(
        "--threads", type=int, default=None, help="CPU-Threads fuer die Inferenz"
    )

    dup_group = parser.add_argument_group("Duplikatunterdrueckung")
    dup_group.add_argument(
        "--no-dedup", action="store_true",
        help="doppelte Boxen derselben Person nicht zusammenfassen",
    )
    dup_group.add_argument(
        "--dedup-iou", type=float, default=DedupConfig.iou,
        help="ab hier gelten zwei Boxen als deckungsgleich",
    )
    dup_group.add_argument(
        "--dedup-containment", type=float, default=DedupConfig.containment,
        help="Anteil der kleineren Box, der in der groesseren liegen muss",
    )
    dup_group.add_argument(
        "--dedup-min-area-ratio", type=float, default=DedupConfig.min_area_ratio,
        help="kleinste zugelassene Flaeche der kleineren Box, relativ",
    )
    dup_group.add_argument(
        "--dedup-min-width-ratio", type=float, default=DedupConfig.min_width_ratio,
        help="kleinste zugelassene Breite der kleineren Box, relativ",
    )
    dup_group.add_argument(
        "--dedup-log", default=None,
        help="Datei fuer die einzelnen Unterdrueckungsentscheidungen",
    )

    trk_group = parser.add_argument_group("Tracking (ByteTrack)")
    trk_group.add_argument(
        "--track-thresh", type=float, default=0.5,
        help="Detection-Score fuer die erste Zuordnungsstufe",
    )
    trk_group.add_argument(
        "--new-track-thresh", type=float, default=0.6,
        help="ab hier darf eine Erkennung einen neuen Track eroeffnen",
    )
    trk_group.add_argument(
        "--match-thresh", type=float, default=0.8,
        help="maximale Zuordnungskosten einer Zuordnung (1 - IoU)",
    )
    trk_group.add_argument(
        "--track-buffer-seconds", type=float, default=1.5,
        help="so viele SEKUNDEN wird ein verlorener Track weitergefuehrt",
    )
    trk_group.add_argument(
        "--min-box-area", type=float, default=0.0,
        help="Tracks mit kleinerer Boxflaeche werden nicht ausgegeben",
    )

    life_group = parser.add_argument_group("Bestaetigung (Track Lifecycle)")
    life_group.add_argument(
        "--confirm-detections", type=int, default=ConfirmationConfig.min_detections,
        help="so oft muss ein Track mindestens zugeordnet worden sein",
    )
    life_group.add_argument(
        "--confirm-continuity", type=float, default=ConfirmationConfig.min_continuity,
        help="Anteil der Gelegenheiten, die eine Erkennung geliefert haben",
    )
    life_group.add_argument(
        "--confirm-duration", type=float, default=ConfirmationConfig.min_duration,
        help="Weg 1: Mindestdauer in Sekunden ...",
    )
    life_group.add_argument(
        "--confirm-confidence", type=float, default=ConfirmationConfig.min_confidence,
        help="... zusammen mit dieser mittleren Confidence",
    )
    life_group.add_argument(
        "--confirm-strong-detections", type=int,
        default=ConfirmationConfig.strong_detections,
        help="Weg 2: Anzahl Zuordnungen mit hohem Detection-Score",
    )
    life_group.add_argument(
        "--confirm-strong-confidence", type=float,
        default=ConfirmationConfig.strong_confidence,
        help="Detection-Score fuer Weg 2 der technischen Track-Bestaetigung",
    )

    role_group = parser.add_argument_group("Rolleneinschaetzung")
    role_group.add_argument(
        "--roles", choices=("none", "motion", "visual"), default="motion",
        help="keine Rollen / nur Bewegungsmerkmale / zusaetzlich Bildmodell",
    )
    role_group.add_argument(
        "--visual-model", default=None,
        help="Bild-Text-Modell fuer die Rollen (Standard: SigLIP 2 base, Apache-2.0)",
    )
    role_group.add_argument(
        "--crops-per-track", type=int, default=4,
        help="so viele Ausschnitte je Track werden visuell bewertet",
    )
    role_group.add_argument(
        "--min-role-score", type=float, default=RoleConfig.min_role_score,
        help="darunter bleibt die Rolle 'unknown'",
    )

    parser.add_argument(
        "--report-min-duration", type=float, default=2.0,
        help="Tracks unter dieser Dauer nicht einzeln auflisten",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="keine Fortschrittsausgabe"
    )
    return parser


def _format_duration(seconds: float) -> str:
    minutes, secs = divmod(seconds, 60)
    return f"{int(minutes):d}:{secs:05.2f} min" if minutes else f"{secs:.2f} s"


def run(args: argparse.Namespace) -> int:
    info = probe_video(args.input)
    cadence = max(0.0, float(args.detection_fps))

    observations_path = args.observations
    summaries_path = args.summaries
    if args.output:
        stem = os.path.splitext(args.output)[0]
        if observations_path is None:
            observations_path = stem + ".jsonl"
        if summaries_path is None:
            summaries_path = stem + ".tracks.jsonl"

    for path in (args.output, observations_path, summaries_path, args.dedup_log):
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    if not args.quiet:
        intervals = measure_frame_intervals(args.input, args.start, 10.0)
        print(
            f"Quelle      {info.path}\n"
            f"            {info.width}x{info.height}, im Mittel {info.fps:.2f} fps, "
            f"{_format_duration(info.duration)}",
            file=sys.stderr,
        )
        if intervals:
            shortest, longest = min(intervals), max(intervals)
            print(
                f"            Bildabstaende im Abschnitt "
                f"{shortest * 1000:.0f}-{longest * 1000:.0f} ms "
                f"({1 / longest:.1f}-{1 / shortest:.1f} fps)",
                file=sys.stderr,
            )
        segment = f"ab {args.start:.2f} s"
        segment += f", {args.duration:.2f} s lang" if args.duration else ", bis zum Ende"
        rate = f"{cadence:.2f} Hz" if cadence > 0 else "jedes Bild"
        print(f"Abschnitt   {segment}; Detection Cadence {rate}", file=sys.stderr)
        print(f"Modell      {args.model}", file=sys.stderr)
        print("Lade Modell ...", file=sys.stderr)

    load_started = time.perf_counter()
    detector = PersonDetector(
        model_id=args.model,
        confidence=args.confidence,
        device=args.device,
        input_size=args.input_size,
        threads=args.threads,
    )

    classifier = None
    crop_config = None
    if args.roles == "visual":
        from .visual import DEFAULT_MODEL as VISUAL_MODEL, CropConfig, RoleClassifier

        model_id = args.visual_model or VISUAL_MODEL
        if not args.quiet:
            print(f"Lade Bildmodell {model_id} ...", file=sys.stderr)
        classifier = RoleClassifier(
            model_id=model_id, device=args.device, threads=args.threads
        )
        crop_config = CropConfig(crops_per_track=max(1, args.crops_per_track))
    load_seconds = time.perf_counter() - load_started

    confirmation = ConfirmationConfig(
        min_detections=args.confirm_detections,
        min_continuity=args.confirm_continuity,
        min_duration=args.confirm_duration,
        min_confidence=args.confirm_confidence,
        strong_detections=args.confirm_strong_detections,
        strong_confidence=args.confirm_strong_confidence,
    )
    tracker = ByteTracker(
        ByteTrackConfig(
            track_thresh=args.track_thresh,
            low_thresh=args.confidence,
            new_track_thresh=args.new_track_thresh,
            match_thresh=args.match_thresh,
            track_buffer_seconds=args.track_buffer_seconds,
            min_box_area=args.min_box_area,
            confirmation=confirmation,
        )
    )

    dedup = DedupConfig(
        enabled=not args.no_dedup,
        iou=args.dedup_iou,
        containment=args.dedup_containment,
        min_area_ratio=args.dedup_min_area_ratio,
        min_width_ratio=args.dedup_min_width_ratio,
    )
    roles = RoleConfig(min_role_score=args.min_role_score)

    context = SourceContext(args.source_id or os.path.abspath(args.input), args.run_id or str(uuid4()))
    reader = FrameReader(info, start=args.start, duration=args.duration, cadence=cadence,
                         context=context)
    pipeline = TrackingPipeline(
        detector,
        tracker,
        width=info.width,
        height=info.height,
        dedup=dedup,
        roles=roles,
        classifier=classifier if args.roles == "visual" else None,
        crop_config=crop_config,
        context=context,
    )

    observations_file = ObservationWriter(observations_path) if observations_path else None
    run_started = time.perf_counter()
    last_report = run_started
    try:
        for frame, observations in pipeline.run(reader, batch_size=args.batch_size):
            if observations_file is not None:
                for obs in observations:
                    observations_file.write(obs)
            now = time.perf_counter()
            if not args.quiet and now - last_report >= 2.0:
                stats = pipeline.stats
                print(
                    f"\r  Bild {stats.frames}  t={frame.timestamp:8.2f} s  "
                    f"aktive Tracks {len(observations):2d}  "
                    f"abgeschlossen {len(pipeline.summaries):3d}  "
                    f"{stats.frames / max(1e-9, now - run_started):5.2f} Bilder/s",
                    end="", file=sys.stderr, flush=True,
                )
                last_report = now
    finally:
        if observations_file is not None:
            observations_file.close()

    if not args.quiet:
        print("\r" + " " * 96 + "\r", end="", file=sys.stderr)

    if summaries_path:
        with SummaryWriter(summaries_path) as writer:
            for summary in pipeline.sorted_summaries():
                writer.write(summary)

    if args.dedup_log:
        with open(args.dedup_log, "w", encoding="utf-8") as handle:
            for decision in pipeline.decisions:
                handle.write(decision.describe() + "\n")

    render_seconds = 0.0
    if args.output:
        render_seconds = render(pipeline, info, args, cadence)

    report(pipeline, load_seconds, render_seconds, args, observations_path, summaries_path)
    return 0


def render(
    pipeline: TrackingPipeline,
    info,
    args: argparse.Namespace,
    cadence: float,
) -> float:
    """Zweiter Durchgang: Debugvideo mit den endgueltigen Rollen zeichnen."""
    started = time.perf_counter()
    if not args.quiet:
        print("Zeichne Debugvideo ...", file=sys.stderr)

    roles = {
        track_id: (summary.role, summary.role_score)
        for track_id, summary in pipeline.summaries.items()
    }
    if args.roles == "none":
        roles = {}
    states = {
        track_id: summary.is_confirmed
        for track_id, summary in pipeline.summaries.items()
    }

    reader = FrameReader(info, start=args.start, duration=args.duration, cadence=cadence)
    fps = cadence if cadence > 0 else info.fps
    writer = FrameWriter(args.output, info.width, info.height, fps)
    try:
        for frame in reader:
            observations = (
                pipeline.timeline[frame.index]
                if frame.index < len(pipeline.timeline)
                else []
            )
            writer.write(
                draw_tracks(
                    frame.image,
                    observations,
                    timestamp=frame.timestamp,
                    frame_index=frame.index,
                    roles=roles or None,
                    states=states or None,
                )
            )
    finally:
        writer.close()
    return time.perf_counter() - started


def _role_table(pipeline: TrackingPipeline, minimum: float) -> None:
    """Die Tabelle fuer die manuelle Kontrolle.

    Bewusst mit *allen* Kandidaten, nicht nur der Entscheidung: nur so faellt
    auf, ob ein Sportler knapp als Zuschauer durchgegangen ist oder ob ein
    ``unknown`` ein echter Gleichstand war.
    """
    summaries = [s for s in pipeline.sorted_summaries() if s.duration >= minimum]
    hidden = len(pipeline.summaries) - len(summaries)
    if not summaries:
        print(f"  (kein Track laenger als {minimum:.1f} s)")
        return

    print("    ID  Zust.  Beginn    Dauer  Beob.   Weg  Tempo  Wachstum  "
          "Hoehe px    Rolle       ath  off  spe  unk")
    for s in summaries:
        f = s.features
        c = s.assessment.candidates if s.assessment else {}
        scores = "".join(
            f"{c.get(role, 0.0):5.2f}"
            for role in ("athlete", "official", "spectator", "unknown")
        )
        # Ein Zeichen reicht: 'C' bestaetigt, 'p' vorlaeufig.
        mark = "C" if s.is_confirmed else "p"
        print(
            f"  {s.track_id:4d}    {mark}  {s.first_seen:8.2f}s {s.duration:6.1f}s "
            f"{s.detections:5d} "
            f"{f.get('path_body_heights', 0.0):5.1f} "
            f"{f.get('average_speed_bh', 0.0):6.2f} "
            f"{f.get('height_growth', 1.0):7.1f}x  "
            f"{f.get('height_start', 0):4.0f}->{f.get('height_end', 0):4.0f}  "
            f"{s.role:10s}{scores}"
        )
    if hidden:
        print(f"  ... sowie {hidden} Tracks unter {minimum:.1f} s Dauer")


def report(
    pipeline: TrackingPipeline,
    load_seconds: float,
    render_seconds: float,
    args: argparse.Namespace,
    observations_path: str | None,
    summaries_path: str | None,
) -> None:
    stats = pipeline.stats
    summaries = pipeline.sorted_summaries()

    print()
    print("Durchsatz")
    print(f"  ausgewertete Bilder       {stats.frames}")
    print(f"  Videolaenge               {stats.video_seconds:.2f} s")
    print(f"  Verarbeitungszeit         {stats.total_seconds:.2f} s "
          f"(Modelle laden zusaetzlich {load_seconds:.2f} s)")
    print(f"  davon Detektion           {stats.detect_seconds:.2f} s "
          f"({stats.detect_seconds / max(1, stats.frames) * 1000:.0f} ms/Bild)")
    print(f"  davon Duplikatpruefung    {stats.dedup_seconds:.2f} s")
    print(f"  davon Tracking            {stats.track_seconds:.2f} s")
    print(f"  davon Crop-Auswahl        {stats.crop_seconds:.2f} s")
    print(f"  davon Rollenmodell        {stats.visual_seconds:.2f} s")
    print(f"  davon Zusammenfassung     {stats.summary_seconds:.2f} s")
    if render_seconds:
        print(f"  Debugvideo zeichnen       {render_seconds:.2f} s (zweiter Durchgang)")
    print(f"  durchschnittlich          {stats.fps:.2f} Bilder/s")
    print(f"  Echtzeitfaktor            {stats.realtime_factor:.2f}x")

    tracker = pipeline.tracker
    print()
    print("Zeitbasis")
    print(f"  Track-Lebensdauer         {tracker.config.track_buffer_seconds:.2f} s")
    print(f"  groesster Update-Abstand  {tracker.max_gap * 1000:.0f} ms")

    confirmed = [s for s in summaries if s.is_confirmed]
    provisional = [s for s in summaries if not s.is_confirmed]
    print()
    print("Track Lifecycle")
    print(f"  Tracks gesamt             {len(summaries)}")
    print(f"  davon bestaetigt          {len(confirmed)} "
          f"({len(confirmed) / max(1, len(summaries)) * 100:.1f} %)")
    print(f"  davon nur vorlaeufig      {len(provisional)} "
          f"({len(provisional) / max(1, len(summaries)) * 100:.1f} %)")
    if confirmed:
        by_reason: dict[str, int] = {}
        for summary in confirmed:
            by_reason[summary.confirmed_by or "?"] = (
                by_reason.get(summary.confirmed_by or "?", 0) + 1
            )
        for reason, count in sorted(by_reason.items()):
            label = {
                "duration": "ueber Dauer und Confidence",
                "confidence": "kurz, aber sehr sicher",
            }.get(reason, reason)
            print(f"    {label:28s}{count}")
        kurz = [s for s in confirmed if s.duration < 1.0]
        print(f"  bestaetigt und unter 1 s  {len(kurz)}")
    if pipeline.skipped_visual:
        print(f"  Bildbewertung gespart     {pipeline.skipped_visual} vorlaeufige Tracks")

    print()
    print("Beobachtungen")
    print(f"  Erkennungen gesamt        {stats.detections}")
    print(f"  davon unterdrueckt        {stats.suppressed} "
          f"({stats.suppressed / max(1, stats.detections) * 100:.1f} % Duplikate)")
    print(f"  Beobachtungen gesamt      {stats.observations}")
    print(f"  Tracks gesamt             {len(summaries)}")

    if summaries:
        durations = sorted(s.duration for s in summaries)
        median = durations[len(durations) // 2]
        print(f"  Trackdauer Median         {median:.2f} s")
        print(f"  Trackdauer laengster      {durations[-1]:.2f} s")
        print(f"  Tracks unter 1 s          {sum(1 for d in durations if d < 1.0)}")
        print(f"  Tracks ab 5 s             {sum(1 for d in durations if d >= 5.0)}")

        print()
        print("Rollen (bestaetigt bezeichnet den technischen Track-Lifecycle)")
        for role in ALL_ROLES:
            group = [s for s in summaries if s.role == role]
            group_confirmed = [s for s in group if s.is_confirmed]
            print(
                f"  {role:10s}  {len(group):4d} Tracks "
                f"({len(group) / len(summaries) * 100:5.1f} %), "
                f"davon bestaetigt: {len(group_confirmed)}"
            )

        print()
        print(f"Tracks ab {args.report_min_duration:.1f} s "
              f"(Weg und Tempo in Koerperhoehen bzw. Koerperhoehen/s)")
        _role_table(pipeline, args.report_min_duration)

    print()
    if args.output:
        print(f"Debugvideo        {args.output}")
    if observations_path:
        print(f"Beobachtungen     {observations_path}")
    if summaries_path:
        print(f"Zusammenfassungen {summaries_path}")
    if args.dedup_log:
        print(f"Duplikatprotokoll {args.dedup_log}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except VideoError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
