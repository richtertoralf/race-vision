"""M3a-Werkzeug: BIB-Eignung und Kandidatenframes aus einem M2.1-Lauf.

    python3 -m racevision.m3a \\
      --scene m2.1-A-crosslauf-sport \\
      --observations debug/m2.1-A-crosslauf-sport.jsonl \\
      --summaries   debug/m2.1-A-crosslauf-sport.tracks.jsonl \\
      --video       crosslauf/finish-live/2026-09-19_09-31-03-941466.mp4 \\
      --out         debug/m3a-candidates

Dieses Werkzeug **rechnet nichts neu**. Es liest die Ausgabe eines
abgeschlossenen M2.1-Laufs -- Beobachtungen und Track-Zusammenfassungen -- und
holt sich zu den ausgewaehlten Zeitpunkten die **Originalframes** aus dem
Quellvideo. Weder Detektor noch Tracker noch Rollenmodell laufen dabei; die
Bestaetigung und die Rolle kommen unveraendert aus M2.1.

Das ist Absicht. M3a soll sich auf denselben Tracks bewegen, die M2.1 gemeldet
hat, damit ein Unterschied im Ergebnis auch wirklich M3a zuzuschreiben ist.

Zwei Durchgaenge
----------------

1. **Ohne Video.** Aus den Boxen entstehen Groessenprofile, die Entscheidung
   ``bib_eligible`` und eine Vorauswahl von Zeitpunkten. Das kostet Sekunden.
2. **Mit Video.** Das Quellvideo wird *einmal* durchdekodiert. Zu jedem
   vorausgewaehlten Zeitpunkt wird der Ausschnitt aus dem Originalframe
   geschnitten und seine Schaerfe gemessen. Erst danach faellt die
   endgueltige Auswahl.

Die Schaerfe braucht die Pixel, die Groesse nicht. Deshalb diese Reihenfolge:
dekodiert wird nur, was die Geometrie schon ueberstanden hat.

Die Ausgabe ist ein Entwicklungsartefakt und gehoert nicht ins Repository.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
from collections import defaultdict

import numpy as np

from .bib import (
    BIN_NAMES,
    BibConfig,
    FrameCandidate,
    TrackProfile,
    crop_box,
    profile_track,
    select_candidates,
    size_bin,
)
from .roles import ALL_ROLES
from .video import FrameReader, VideoError, probe_video
from .visual import sharpness

# Wie genau ein dekodierter Zeitstempel zu einem aus der Beobachtungsdatei
# passen muss. Die Beobachtungsdatei rundet auf Millisekunden; zwei Bilder
# liegen nie so dicht beieinander, dass daraus eine Verwechslung wuerde.
TIME_TOLERANCE = 0.002


# -- Einlesen der M2.1-Ausgabe ------------------------------------------------


def load_summaries(path: str) -> dict[int, dict]:
    summaries: dict[int, dict] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                record = json.loads(line)
                summaries[int(record["track_id"])] = record
    return summaries


def load_observations(path: str) -> dict[int, list[dict]]:
    """Gruppiert die Beobachtungen nach Track, in zeitlicher Reihenfolge.

    Die Datei ist bereits chronologisch geschrieben; innerhalb eines Tracks
    bleibt die Reihenfolge damit erhalten.
    """
    by_track: dict[int, list[dict]] = defaultdict(list)
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            by_track[int(record["track_id"])].append(
                {
                    "timestamp": float(record["timestamp"]),
                    "bbox": record["bbox"],
                    "confidence": float(record.get("confidence", 0.0)),
                    "frame": int(record.get("frame", -1)),
                    "state": record.get("state", "provisional"),
                }
            )
    return dict(by_track)


# -- Menschliche Ground Truth (M2.2) ------------------------------------------


class GroundTruthError(RuntimeError):
    pass


def load_ground_truth(path: str, session_key: str) -> tuple[dict[int, dict], dict]:
    """Liest die menschlichen Urteile **einer** Sichtungssitzung.

    Die Datei wird ausschliesslich gelesen. Sie entsteht im Sichtungswerkzeug
    des Original-Checkouts und ist dort die Quelle der Wahrheit; M3a schreibt
    nie hinein.

    ``session_key`` ist das Debugvideo, an dem gesichtet wurde -- etwa
    ``debug/m2.1-F-sayda-dicht.mp4``. Die Track-Kennungen gelten **nur**
    innerhalb genau dieses Laufs. Eine Kennung aus einer anderen Sitzung auf
    diesen Lauf zu uebertragen waere geraten, und geraten wird hier nicht.
    """
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    sessions = data.get("sessions", {})
    session = sessions.get(session_key)
    if session is None:
        known = "\n  ".join(sorted(sessions)) or "(keine)"
        raise GroundTruthError(
            f"'{session_key}' steht nicht in {path}.\nGesichtet wurde:\n  {known}"
        )
    entries = {int(key): value for key, value in session.get("tracks", {}).items()}
    return entries, session


def verify_ground_truth(
    entries: dict[int, dict], observations: dict[int, list[dict]]
) -> list[str]:
    """Prueft, ob die Urteile wirklich zu **dieser** Lauf-Ausgabe gehoeren.

    M2.2 speichert zu jedem Urteil nicht nur die Track-Kennung, sondern auch
    Zeitpunkt, Bildnummer und Box -- ausdruecklich deshalb, weil Kennungen
    zwischen Laeufen nicht stabil sind. Genau das wird hier ausgenutzt: passt
    die gespeicherte Box zur Box desselben Tracks zum selben Zeitpunkt, ist es
    derselbe Lauf. Passt sie nicht, wird nicht zurechtgebogen, sondern
    abgebrochen.
    """
    problems: list[str] = []
    for track_id, entry in sorted(entries.items()):
        stamp = round(float(entry["t"]), 3)
        rows = observations.get(track_id, [])
        match = next((r for r in rows if round(r["timestamp"], 3) == stamp), None)
        if match is None:
            problems.append(
                f"Track {track_id}: zur bewerteten Zeit {stamp:.3f} s gibt es in "
                f"dieser Ausgabe keine Beobachtung"
            )
            continue
        recorded = entry.get("bbox")
        if recorded and any(
            abs(float(a) - float(b)) > 0.15 for a, b in zip(match["bbox"], recorded)
        ):
            problems.append(
                f"Track {track_id} bei {stamp:.3f} s: Box {match['bbox']} "
                f"weicht von der bewerteten Box {recorded} ab"
            )
        frame = entry.get("frame")
        if frame is not None and int(frame) != int(match["frame"]):
            problems.append(
                f"Track {track_id} bei {stamp:.3f} s: Bild {match['frame']} "
                f"statt bewertetem Bild {frame}"
            )
    return problems


def _count_roles(entries: dict[int, dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entry in entries.values():
        role = str(entry.get("human_role"))
        counts[role] = counts.get(role, 0) + 1
    return counts


# -- Durchgang 1: Profile ohne Video ------------------------------------------


def build_profiles(
    observations: dict[int, list[dict]],
    summaries: dict[int, dict],
    width: int,
    height: int,
    config: BibConfig,
    human_roles: dict[int, str] | None = None,
) -> list[TrackProfile]:
    human = human_roles or {}
    profiles = [
        profile_track(
            track_id, rows, summaries.get(track_id), width, height, config,
            human_role=human.get(track_id),
        )
        for track_id, rows in observations.items()
    ]
    profiles.sort(key=lambda p: p.first_seen)
    return profiles


# -- Durchgang 2: Originalframes ----------------------------------------------


def _needed(profiles: list[TrackProfile]) -> tuple[np.ndarray, dict[float, list]]:
    """Sammelt die Zeitpunkte, zu denen ein Originalframe gebraucht wird."""
    wanted: dict[float, list[tuple[TrackProfile, FrameCandidate]]] = defaultdict(list)
    for profile in profiles:
        for candidate in profile.candidates:
            wanted[candidate.timestamp].append((profile, candidate))
    return np.array(sorted(wanted), dtype=np.float64), dict(wanted)


def harvest_crops(
    video: str,
    profiles: list[TrackProfile],
    config: BibConfig,
    on_track_ready,
    quiet: bool = False,
) -> dict:
    """Holt zu jedem vorausgewaehlten Zeitpunkt den Ausschnitt aus dem Original.

    Das Video wird **einmal** und vollstaendig dekodiert -- ohne Cadence, weil
    genau die Bilder gebraucht werden, die M2.1 damals ausgewertet hat, und
    nicht ein neues Raster. Dekodieren ist billig; ein eigener Suchlauf je
    Ausschnitt waere es nicht.

    Ein Track wird ``on_track_ready`` uebergeben, sobald sein letzter
    vorausgewaehlter Zeitpunkt vorbeigelaufen ist. Danach sind seine
    Bildausschnitte wieder frei. Ohne das haette am Ende der ganze Lauf im
    Speicher gelegen -- bei einem langen Video sind das Gigabyte.
    """
    times, wanted = _needed(profiles)
    stats = {"decoded": 0, "matched": 0, "missing": 0, "seconds": 0.0, "peak_tracks": 0}
    if times.size == 0:
        return stats

    remaining = {p.track_id: len(p.candidates) for p in profiles if p.candidates}
    by_track = {p.track_id: p for p in profiles}
    held: dict[int, dict[float, np.ndarray]] = defaultdict(dict)

    info = probe_video(video)
    # Grosszuegig um das benoetigte Fenster herum, damit der Tastensprung von
    # ffmpeg nicht den ersten gesuchten Zeitpunkt verschluckt.
    start = max(0.0, float(times[0]) - 2.0)
    duration = float(times[-1]) - start + 2.0

    started = time.perf_counter()
    reader = FrameReader(info, start=start, duration=duration, cadence=0.0)
    seen: set[float] = set()
    last_report = started
    for frame in reader:
        stats["decoded"] += 1
        index = int(np.searchsorted(times, frame.timestamp))
        for probe in (index - 1, index):
            if not 0 <= probe < times.size:
                continue
            key = float(times[probe])
            if abs(key - frame.timestamp) > TIME_TOLERANCE or key in seen:
                continue
            seen.add(key)
            stats["matched"] += 1
            for profile, candidate in wanted[key]:
                box = crop_box(candidate.bbox, info.width, info.height, config)
                if box is not None:
                    x1, y1, x2, y2 = box
                    candidate.sharpness = sharpness(frame.image[y1:y2, x1:x2])
                    candidate.crop_size = (x2 - x1, y2 - y1)
                    held[profile.track_id][key] = np.ascontiguousarray(
                        frame.image[y1:y2, x1:x2]
                    )
                remaining[profile.track_id] -= 1
                if remaining[profile.track_id] <= 0:
                    on_track_ready(profile, held.pop(profile.track_id, {}))
                    del remaining[profile.track_id]
        stats["peak_tracks"] = max(stats["peak_tracks"], len(held))
        now = time.perf_counter()
        if not quiet and now - last_report >= 2.0:
            print(
                f"\r  dekodiert {stats['decoded']:6d}  t={frame.timestamp:8.2f} s  "
                f"Ausschnitte {stats['matched']:5d}/{times.size}",
                end="", file=sys.stderr, flush=True,
            )
            last_report = now
    if not quiet:
        print("\r" + " " * 78 + "\r", end="", file=sys.stderr)

    # Was uebrig bleibt, hat nicht alle Zeitpunkte wiedergefunden. Es wird
    # trotzdem abgeschlossen -- mit dem, was da ist.
    for track_id in list(remaining):
        on_track_ready(by_track[track_id], held.pop(track_id, {}))

    stats["missing"] = int(times.size) - stats["matched"]
    stats["seconds"] = time.perf_counter() - started
    return stats


# -- Ausgabe ------------------------------------------------------------------


class CropWriter:
    """Waehlt beim Trackabschluss endgueltig aus und schreibt die Ausschnitte.

    Geschrieben wird **unskaliert**. Der Ausschnitt ist ein Stueck
    Originalbild, nichts weiter -- jede Skalierung wuerde die Frage, wie viele
    echte Pixel auf einer Startnummer liegen, unbeantwortbar machen.
    """

    def __init__(self, directory: str, config: BibConfig, image_format: str = "jpg") -> None:
        self.directory = directory
        self.config = config
        self.format = image_format
        self.written = 0

    def __call__(self, profile: TrackProfile, crops: dict[float, np.ndarray]) -> None:
        from PIL import Image

        available = [c for c in profile.candidates if c.timestamp in crops]
        profile.candidates = select_candidates(available, self.config)
        if not profile.candidates:
            profile.bib_eligible = False
            profile.reason = "kein Originalframe gefunden"
            return

        folder = os.path.join(self.directory, f"track-{profile.track_id:04d}")
        os.makedirs(folder, exist_ok=True)
        for number, candidate in enumerate(profile.candidates, start=1):
            name = f"{number:02d}_t{candidate.timestamp:09.3f}.{self.format}"
            path = os.path.join(folder, name)
            picture = Image.fromarray(crops[candidate.timestamp])
            if self.format == "jpg":
                # Qualitaet 95 ohne Farbunterabtastung: zwischen Auge und
                # Startnummer soll keine weitere Kompressionsstufe liegen.
                # Das Quellmaterial ist schon H.264.
                picture.save(path, quality=95, subsampling=0)
            else:
                picture.save(path)
            candidate.crop_path = os.path.relpath(path, self.directory)
            self.written += 1


def write_tracks(profiles: list[TrackProfile], path: str, meta: dict) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"meta": meta}, ensure_ascii=False) + "\n")
        for profile in profiles:
            handle.write(json.dumps(profile.to_dict(), ensure_ascii=False) + "\n")


_STYLE = """
:root { color-scheme: light dark; --line: #8884; --fg: #111; --bg: #fff; --dim: #666; }
@media (prefers-color-scheme: dark) { :root { --fg: #e8e8e8; --bg: #121212; --dim: #9a9a9a; } }
body { background: var(--bg); color: var(--fg);
       font: 14px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
       margin: 0 auto; padding: 24px 16px 96px; max-width: 1500px; }
h1 { font-size: 22px; margin: 0 0 4px; }
h2 { font-size: 17px; margin: 40px 0 6px; border-bottom: 1px solid var(--line); padding-bottom: 4px; }
h3 { font-size: 14px; margin: 24px 0 6px; font-weight: 600; }
p.lead { color: var(--dim); margin: 0 0 20px; max-width: 70ch; }
table { border-collapse: collapse; font-variant-numeric: tabular-nums; margin: 8px 0 16px; }
th, td { border-bottom: 1px solid var(--line); padding: 3px 10px 3px 0; text-align: right; }
th:first-child, td:first-child, th.l, td.l { text-align: left; }
th { color: var(--dim); font-weight: 600; }
.row { display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-end; margin-bottom: 10px; }
figure { margin: 0; }
figure img { display: block; border: 1px solid var(--line); background: #0002; }
figcaption { color: var(--dim); font-size: 11px; font-variant-numeric: tabular-nums;
             margin-top: 3px; max-width: 320px; }
.bin { font-weight: 600; color: var(--fg); }
nav a { margin-right: 14px; }
.note { color: var(--dim); font-size: 12px; }
"""


def _considered(profiles: list[TrackProfile], config: BibConfig) -> list[TrackProfile]:
    """Die Tracks, ueber die diese Auswertung ueberhaupt spricht.

    Mit menschlicher Ground Truth sind das die gesichteten Tracks mit dem
    verlangten Urteil; ohne sie die der automatischen Rolle. In beiden Faellen
    zusaetzlich bestaetigt -- Lebenszyklus und Rolle sind zwei verschiedene
    Aussagen, und M3a verlangt beide.
    """
    if config.require_human_role:
        return [
            p for p in profiles
            if p.human_role in config.require_human_role
            and (not config.confirmed_only or p.state == "confirmed")
        ]
    return [
        p for p in profiles
        if (not config.confirmed_only or p.state == "confirmed")
        and (not config.roles or p.role in config.roles)
    ]


def _ladder_entry(profile: TrackProfile) -> FrameCandidate | None:
    """Das groesste Bild eines Tracks -- das ist der beste Fall fuer die Frage,
    ab wann eine Nummer lesbar ist."""
    with_crop = [c for c in profile.candidates if c.crop_path]
    if not with_crop:
        return None
    return max(with_crop, key=lambda c: c.geometry.height_px)


def write_index(
    profiles: list[TrackProfile], path: str, meta: dict, config: BibConfig
) -> None:
    """Eine statische Seite, auf der man die Originalausschnitte ansieht.

    Die Ausschnitte stehen in **Originalgroesse** auf der Seite. Nichts wird
    hochskaliert -- die Frage lautet ja gerade, wie viele echte Pixel auf einer
    Startnummer liegen, und eine hochgerechnete Ansicht wuerde genau diese
    Frage verfaelschen.
    """
    eligible = [p for p in profiles if p.bib_eligible and p.candidates]
    considered = _considered(profiles, config)
    rejected = [p for p in considered if not p.bib_eligible]

    out: list[str] = []
    a = out.append
    esc = html.escape

    a("<!doctype html><html lang='de'><meta charset='utf-8'>")
    a(f"<title>M3a Kandidaten - {esc(meta['scene'])}</title>")
    a(f"<style>{_STYLE}</style>")
    a(f"<h1>M3a &ndash; BIB-Kandidaten: {esc(meta['scene'])}</h1>")
    a(
        "<p class='lead'>Ausschnitte aus dem <b>Originalframe</b> "
        f"({meta['width']}&times;{meta['height']}), unskaliert. "
        "Es ist keine Startnummer erkannt worden &ndash; gezeigt wird nur, "
        "welche Bilder ein Leseversuch bekommen w&uuml;rde.</p>"
    )
    a("<nav><a href='#leiter'>Gr&ouml;&szlig;enleiter</a>"
      "<a href='#tracks'>Tracks einzeln</a>"
      "<a href='#verworfen'>Verworfen</a></nav>")

    a("<table><tr><th class='l'>&nbsp;</th><th>Wert</th></tr>")
    truth = meta.get("ground_truth")
    for label, value in (
        ("Quelle", esc(os.path.basename(meta["video"]))),
        (
            "Auswahl",
            (
                "menschliche Ground Truth: "
                + esc(", ".join(config.require_human_role))
                + f" ({truth['session']})"
                if truth else
                "automatische Rolle: " + esc(", ".join(config.roles) or "alle")
            ),
        ),
        ("Tracks in der Szene", meta["tracks_total"]),
        ("davon betrachtet", len(considered)),
        ("davon bib_eligible", len(eligible)),
        ("Schwelle person_height_ratio", f"{config.min_height_ratio:.0%}"),
        ("Schwelle person_height_px", f"{config.min_height_px:.0f} px"),
        ("Kandidaten je Track", config.candidates_per_track),
    ):
        a(f"<tr><td class='l'>{label}</td><td>{value}</td></tr>")
    a("</table>")

    # -- Groessenleiter -------------------------------------------------------
    a("<h2 id='leiter'>Gr&ouml;&szlig;enleiter</h2>")
    a(
        "<p class='lead'>"
        + (
            "<b>Alle</b> gew&auml;hlten Bilder, aufsteigend nach Personenh&ouml;he. "
            "Jede Person kommt mehrfach vor &ndash; einmal je Gr&ouml;&szlig;enbereich."
            if config.ladder else
            "Je Track das <b>gr&ouml;&szlig;te</b> gew&auml;hlte Bild, aufsteigend "
            "nach Personenh&ouml;he."
        )
        + " Von oben nach unten lesen: ab welcher Zeile w&auml;re eine Startnummer "
          "&uuml;berhaupt zu entziffern?</p>"
    )
    if config.ladder:
        ladder = [(p, c) for p in eligible for c in p.candidates if c.crop_path]
    else:
        ladder = [(p, _ladder_entry(p)) for p in eligible]
        ladder = [(p, c) for p, c in ladder if c is not None]
    ladder.sort(key=lambda pair: pair[1].geometry.height_px)

    current = None
    for profile, candidate in ladder:
        name = size_bin(candidate.geometry.height_ratio)
        if name != current:
            if current is not None:
                a("</div>")
            a(f"<h3 class='bin'>{esc(name)} der Bildh&ouml;he</h3><div class='row'>")
            current = name
        a(_figure(profile, candidate))
    if current is not None:
        a("</div>")

    # -- Tracks einzeln -------------------------------------------------------
    a("<h2 id='tracks'>Tracks einzeln</h2>")
    a(
        "<p class='lead'>"
        + (
            "Alle gew&auml;hlten Kandidaten je Track, klein zuerst. Dieselbe "
            "Person, dasselbe Trikot, dieselbe Nummerngr&ouml;&szlig;e &ndash; "
            "nur die Entfernung &auml;ndert sich."
            if config.ladder else
            "Alle gew&auml;hlten Kandidaten je Track, zeitlich sortiert. Hier "
            "f&auml;llt auf, ob die Auswahl wirklich verschiedene Momente trifft "
            "oder f&uuml;nfmal dieselbe Pose."
        )
        + "</p>"
    )
    for profile in sorted(eligible, key=lambda p: -p.max_height_ratio):
        a(
            f"<h3>Track {profile.track_id} &middot; {esc(profile.role)} "
            f"{profile.role_score:.2f} &middot; {profile.first_seen:.1f}&ndash;"
            f"{profile.last_seen:.1f}&nbsp;s ({profile.duration:.1f}&nbsp;s) "
            f"&middot; max {profile.max_height_px:.0f}&nbsp;px "
            f"({profile.max_height_ratio:.1%}) &middot; "
            f"{profile.usable_frames} brauchbare Bilder, davon "
            f"{len(profile.candidates)} gew&auml;hlt</h3>"
        )
        a("<div class='row'>")
        for candidate in profile.candidates:
            a(_figure(profile, candidate, with_track=False))
        a("</div>")

    # -- Verworfen ------------------------------------------------------------
    a("<h2 id='verworfen'>Verworfen</h2>")
    a(
        "<p class='lead'>Betrachtete Tracks ohne ein einziges brauchbares Bild. "
        "Der Grund ist der erste, der zugetroffen hat.</p>"
    )
    if rejected:
        a("<table><tr><th class='l'>Track</th><th>Beginn</th><th>Dauer</th>"
          "<th>Beob.</th><th>max px</th><th>max %</th><th class='l'>Grund</th></tr>")
        for profile in sorted(rejected, key=lambda p: -p.max_height_ratio):
            a(
                f"<tr><td class='l'>{profile.track_id}</td>"
                f"<td>{profile.first_seen:.1f} s</td>"
                f"<td>{profile.duration:.1f} s</td>"
                f"<td>{profile.detections}</td>"
                f"<td>{profile.max_height_px:.0f}</td>"
                f"<td>{profile.max_height_ratio:.1%}</td>"
                f"<td class='l'>{esc(profile.reason)}</td></tr>"
            )
        a("</table>")
    else:
        a("<p class='note'>keiner</p>")

    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")


def write_overview(out_dir: str) -> str:
    """Schreibt eine Startseite ueber alle Szenen im Ausgabeverzeichnis.

    Damit es einen Ort gibt, den man aufmacht -- statt sechs Dateipfade zu
    tippen. Die Seite liest bei jedem Lauf neu, was danebenliegt; sie ist
    keine gepflegte Liste, sondern ein Verzeichnis.
    """
    rows: list[tuple[str, dict, int, int]] = []
    for name in sorted(os.listdir(out_dir)):
        path = os.path.join(out_dir, name, "tracks.jsonl")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as handle:
            meta = json.loads(handle.readline()).get("meta", {})
            eligible = crops = 0
            for line in handle:
                record = json.loads(line)
                if record.get("bib_eligible"):
                    eligible += 1
                    crops += len(record.get("candidates", []))
        rows.append((name, meta, eligible, crops))

    out = [
        "<!doctype html><html lang='de'><meta charset='utf-8'>",
        "<title>M3a Kandidaten</title>",
        f"<style>{_STYLE}</style>",
        "<h1>M3a &ndash; BIB-Kandidaten</h1>",
        "<p class='lead'>Ausschnitte aus den Originalframes bereits "
        "abgeschlossener M2.1-L&auml;ufe. Keine Startnummer ist erkannt "
        "worden &ndash; gezeigt wird, welche Bilder ein Leseversuch "
        "bek&auml;me.</p>",
        "<table><tr><th class='l'>Szene</th><th>Quelle</th><th>Tracks</th>"
        "<th>bib_eligible</th><th>Ausschnitte</th><th>Schwelle</th></tr>",
    ]
    for name, meta, eligible, crops in rows:
        config = meta.get("config", {})
        ratio = config.get("min_height_ratio", 0.0)
        out.append(
            f"<tr><td class='l'><a href='{html.escape(name)}/index.html'>"
            f"{html.escape(name)}</a></td>"
            f"<td>{html.escape(os.path.basename(meta.get('video', '')))}</td>"
            f"<td>{meta.get('tracks_total', 0)}</td>"
            f"<td>{eligible}</td><td>{crops}</td>"
            f"<td>{ratio:.0%}"
            + (" &middot; Leiter" if config.get("ladder") else "")
            + "</td></tr>"
        )
    out.append("</table>")
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")
    return path


def _figure(profile: TrackProfile, candidate: FrameCandidate, with_track: bool = True) -> str:
    geo = candidate.geometry
    width, height = candidate.crop_size or (0, 0)
    label = f"Track {profile.track_id} &middot; " if with_track else ""
    edges = geo.to_dict()["edges"]
    return (
        f"<figure><img src='{html.escape(candidate.crop_path or '')}' "
        f"width='{width}' height='{height}' loading='lazy' "
        f"alt='Track {profile.track_id} bei {candidate.timestamp:.3f} s'>"
        f"<figcaption>{label}{candidate.timestamp:.2f}&nbsp;s<br>"
        f"{geo.height_px:.0f}&nbsp;px = {geo.height_ratio:.1%} &middot; "
        f"conf {candidate.confidence:.2f} &middot; "
        f"sch&auml;rfe {candidate.sharpness:.0f} &middot; "
        f"score {candidate.score:.2f}"
        + (f" &middot; Rand {edges}" if edges else "")
        + "</figcaption></figure>"
    )


# -- Bericht ------------------------------------------------------------------


def report(
    profiles: list[TrackProfile],
    config: BibConfig,
    meta: dict,
    harvest_stats: dict,
    seconds: dict,
) -> None:
    considered = _considered(profiles, config)
    eligible = [p for p in considered if p.bib_eligible]
    confirmed = [p for p in profiles if p.state == "confirmed"]

    print()
    print(f"Szene {meta['scene']}  ({meta['width']}x{meta['height']}, "
          f"{meta['first_seen']:.0f}-{meta['last_seen']:.0f} s)")

    truth = meta.get("ground_truth")
    if truth:
        judged = [p for p in profiles if p.human_role is not None]
        wanted = [p for p in judged if p.human_role in config.require_human_role]
        print()
        print("Menschliche Ground Truth (M2.2, nur gelesen)")
        print(f"  Datei                     {truth['file']}")
        print(f"  Sichtungssitzung          {truth['session']}")
        print(f"  Sichtung                  "
              f"{truth['coverage'] or 'teilweise / nicht vermerkt'}")
        print(f"  bewertete Tracks          {truth['reviewed']}")
        for role, count in sorted(truth["counts"].items(), key=lambda kv: -kv[1]):
            print(f"    {role:24s}{count:4d}")
        if truth["missing_athletes"]:
            print(f"  vom Menschen vermisste Athleten ohne Track: "
                  f"{truth['missing_athletes']}")
        print(f"  Zuordnung geprueft        ueber Zeitpunkt, Bild und Box")
        print(f"  verwendet werden          "
              f"{', '.join(config.require_human_role)} und state == confirmed")
        not_confirmed = [p for p in wanted if p.state != "confirmed"]
        if not_confirmed:
            print(f"  davon nicht bestaetigt    {len(not_confirmed)} "
                  f"(Tracks {', '.join(str(p.track_id) for p in not_confirmed)})")
        # Was die automatische Rolle aus diesen Tracks gemacht haette --
        # der eigentliche Grund, warum jetzt der Mensch entscheidet.
        by_auto: dict[str, int] = {}
        for profile in considered:
            by_auto[profile.role] = by_auto.get(profile.role, 0) + 1
        print("  automatische Rolle dieser Tracks:")
        for role, count in sorted(by_auto.items(), key=lambda kv: -kv[1]):
            marker = "" if role == "athlete" else "   <- von der Heuristik verfehlt"
            print(f"    {role:24s}{count:4d}{marker}")

    if config.require_human_role:
        print()
        print("Groessenverteilung der menschlich bestaetigten Athleten")
        header = "  " + "".join(name.rjust(8) for name in BIN_NAMES)
        print(header + "   Tracks")
        counts = [
            sum(1 for p in considered if size_bin(p.max_height_ratio) == n)
            for n in BIN_NAMES
        ]
        print("  " + "".join(f"{c:8d}" for c in counts) + f"{len(considered):9d}")
        print()
        print("  Track  Dauer   Beob.   max px   max %   Bin      usable  Fenster  auto")
        for profile in sorted(considered, key=lambda p: -p.max_height_ratio):
            print(
                f"  {profile.track_id:5d} {profile.duration:6.1f}s {profile.detections:6d} "
                f"{profile.max_height_px:8.1f} {profile.max_height_ratio:6.1%}   "
                f"{size_bin(profile.max_height_ratio):8s} {profile.usable_frames:5d} "
                f"{profile.usable_span:7.2f}s  {profile.role}"
            )

    print()
    print("Groessenverteilung aller bestaetigten Tracks nach *automatischer* Rolle")
    roles = [r for r in ALL_ROLES if any(p.role == r for p in confirmed)]
    header = "  " + "Rolle".ljust(11) + "".join(name.rjust(8) for name in BIN_NAMES)
    print(header + "   Tracks")
    for role in roles:
        group = [p for p in confirmed if p.role == role]
        counts = [sum(1 for p in group if size_bin(p.max_height_ratio) == n) for n in BIN_NAMES]
        print("  " + role.ljust(11) + "".join(f"{c:8d}" for c in counts) + f"{len(group):9d}")
    counts = [sum(1 for p in confirmed if size_bin(p.max_height_ratio) == n) for n in BIN_NAMES]
    print("  " + "zusammen".ljust(11) + "".join(f"{c:8d}" for c in counts) + f"{len(confirmed):9d}")
    print("  (nur bestaetigte Tracks; vorlaeufige stehen nicht in dieser Tabelle."
          " Die Rolle ist hier die automatische Einschaetzung aus M2, nicht das"
          " menschliche Urteil.)")

    print()
    print("BIB-Eignung")
    if config.require_human_role:
        print(f"  Auswahl ueber             menschliche Ground Truth "
              f"({', '.join(config.require_human_role)})")
    else:
        print(f"  Auswahl ueber             automatische Rolle "
              f"({', '.join(config.roles) or 'alle'})")
    print(f"  bestaetigte Tracks        {len(confirmed)}")
    print(f"  davon betrachtet          {len(considered)}")
    print(f"  davon bib_eligible        {len(eligible)} "
          f"({len(eligible) / max(1, len(considered)) * 100:.0f} %)")
    if considered:
        reasons: dict[str, int] = {}
        for profile in considered:
            if not profile.bib_eligible:
                reasons[profile.reason] = reasons.get(profile.reason, 0) + 1
        for reason, count in sorted(reasons.items(), key=lambda kv: -kv[1]):
            print(f"    {reason:44s}{count:4d}")

    if eligible:
        spans = sorted(p.usable_span for p in eligible)
        frames = sorted(p.usable_frames for p in eligible)
        print()
        print("Brauchbares Fenster je geeignetem Track")
        print(f"  brauchbare Bilder Median  {frames[len(frames) // 2]}")
        print(f"  brauchbare Bilder min/max {frames[0]} / {frames[-1]}")
        print(f"  Fenster Median            {spans[len(spans) // 2]:.2f} s")
        print(f"  Fenster min/max           {spans[0]:.2f} s / {spans[-1]:.2f} s")
        chosen = sum(len(p.candidates) for p in eligible)
        print(f"  gewaehlte Kandidaten      {chosen} "
              f"({chosen / len(eligible):.1f} je Track)")

    # Was die Rollenschranke kostet: bestaetigte Tracks, die gross genug
    # werden, aber nicht 'athlete' heissen. Das gehoert in den Bericht und
    # nicht in eine Fussnote -- es ist die wichtigste offene Frage.
    if config.roles and not config.require_human_role:
        missed = [
            p for p in confirmed
            if p.role not in config.roles
            and p.max_height_ratio >= config.min_height_ratio
            and p.max_height_px >= config.min_height_px
        ]
        if missed:
            print()
            print(f"  Achtung: {len(missed)} bestaetigte Tracks erreichen BIB-taugliche "
                  f"Groesse, tragen aber eine andere Rolle:")
            by_role: dict[str, int] = {}
            for profile in missed:
                by_role[profile.role] = by_role.get(profile.role, 0) + 1
            for role, count in sorted(by_role.items(), key=lambda kv: -kv[1]):
                print(f"    {role:44s}{count:4d}")

    print()
    print("Laufzeit")
    print(f"  Profile (ohne Video)      {seconds['profiles']:.2f} s")
    print(f"  Originalframes holen      {harvest_stats['seconds']:.2f} s "
          f"({harvest_stats['decoded']} Bilder dekodiert, "
          f"{harvest_stats['matched']} getroffen, "
          f"hoechstens {harvest_stats['peak_tracks']} Tracks gleichzeitig im Speicher)")
    if harvest_stats["missing"]:
        print(f"  nicht gefunden            {harvest_stats['missing']} Zeitpunkte")
    print(f"  geschriebene Ausschnitte  {seconds['written']}")
    print(f"  Seite und Metadaten       {seconds['write']:.2f} s")
    print(f"  gesamt                    {seconds['total']:.2f} s")


# -- Kommandozeile ------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    defaults = BibConfig()
    parser = argparse.ArgumentParser(
        prog="python3 -m racevision.m3a",
        description=(
            "Beurteilt aus einem abgeschlossenen M2.1-Lauf, welche bestaetigten "
            "Tracks gross genug fuer einen Startnummernversuch sind, und "
            "schneidet die besten Originalframes heraus. Liest keine "
            "Startnummer."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--scene", required=True, help="Name der Szene fuer die Ausgabe")
    parser.add_argument("--observations", required=True, help="M2.1-Beobachtungen (.jsonl)")
    parser.add_argument("--summaries", required=True, help="M2.1-Zusammenfassungen (.tracks.jsonl)")
    parser.add_argument("--video", required=True, help="das urspruengliche Quellvideo")
    parser.add_argument("--out", default="debug/m3a-candidates", help="Ausgabeverzeichnis")
    parser.add_argument(
        "--format", choices=("jpg", "png"), default="jpg",
        help="Bildformat der Ausschnitte (png ist verlustfrei und deutlich groesser)",
    )

    gate = parser.add_argument_group("BIB-Eignung")
    gate.add_argument(
        "--min-height-ratio", type=float, default=defaults.min_height_ratio,
        help="Boxhoehe geteilt durch Bildhoehe der Quelle",
    )
    gate.add_argument(
        "--min-height-px", type=float, default=defaults.min_height_px,
        help="Boxhoehe im Originalbild",
    )
    gate.add_argument(
        "--min-confidence", type=float, default=defaults.min_confidence,
        help="unterste Detection-Confidence eines Kandidatenbildes",
    )
    gate.add_argument(
        "--roles", default=",".join(defaults.roles),
        help="betrachtete *automatische* Rollen, mit Komma getrennt; "
             "'alle' hebt die Schranke auf. Wirkungslos, sobald "
             "--ground-truth gesetzt ist",
    )
    gate.add_argument(
        "--ground-truth", default=None,
        help="menschliche Ground Truth aus M2.2 (JSON). Ist sie gesetzt, "
             "entscheidet allein das menschliche Urteil, welche Tracks "
             "betrachtet werden -- die automatische Rolle wird nur noch "
             "mitgeschrieben. Die Datei wird ausschliesslich gelesen.",
    )
    gate.add_argument(
        "--ground-truth-session", default=None,
        help="Debugvideo der Sichtungssitzung "
             "(Standard: 'debug/<szene>.mp4')",
    )
    gate.add_argument(
        "--human-role", default="athlete",
        help="welche menschlichen Urteile zaehlen, mit Komma getrennt",
    )
    gate.add_argument(
        "--include-provisional", action="store_true",
        help="auch nicht bestaetigte Tracks betrachten (nur zur Untersuchung)",
    )
    gate.add_argument(
        "--allow-side-edge", action="store_true",
        help="seitlich angeschnittene Boxen zulassen",
    )

    pick = parser.add_argument_group("Auswahl")
    pick.add_argument(
        "--candidates", type=int, default=defaults.candidates_per_track,
        help="Kandidatenframes je geeignetem Track",
    )
    pick.add_argument(
        "--min-spacing", type=float, default=defaults.min_spacing,
        help="Mindestabstand zweier Kandidaten in Sekunden",
    )
    pick.add_argument(
        "--margin", type=float, default=defaults.margin,
        help="Kontext um die Box, Anteil der Boxgroesse",
    )
    pick.add_argument(
        "--ladder", action="store_true",
        help="Untersuchungsbetrieb: je Groessenbereich ein Bild statt einer "
             "zeitlichen Verteilung -- zeigt dieselbe Person von klein nach gross",
    )
    parser.add_argument("--quiet", action="store_true", help="keine Fortschrittsausgabe")
    return parser


def config_from_args(args: argparse.Namespace) -> BibConfig:
    roles = tuple(
        r.strip() for r in args.roles.split(",") if r.strip() and r.strip() != "alle"
    )
    human = ()
    if args.ground_truth:
        human = tuple(r.strip() for r in args.human_role.split(",") if r.strip())
        # Die automatische Rolle darf dann nichts mehr aussortieren. Genau
        # das ist der Zweck: Fehler der Rollenheuristik sollen nicht als
        # BIB-Fehler wiederauftauchen.
        roles = ()
    return BibConfig(
        min_height_ratio=args.min_height_ratio,
        min_height_px=args.min_height_px,
        min_confidence=args.min_confidence,
        reject_side_edge=not args.allow_side_edge,
        candidates_per_track=max(1, args.candidates),
        min_spacing=args.min_spacing,
        margin=args.margin,
        roles=roles,
        require_human_role=human,
        confirmed_only=not args.include_provisional,
        ladder=args.ladder,
    )


def run(args: argparse.Namespace) -> int:
    config = config_from_args(args)
    started = time.perf_counter()

    info = probe_video(args.video)
    directory = os.path.join(args.out, args.scene)
    os.makedirs(directory, exist_ok=True)

    t0 = time.perf_counter()
    summaries = load_summaries(args.summaries)
    observations = load_observations(args.observations)

    human_roles: dict[int, str] = {}
    ground_truth: dict = {}
    if args.ground_truth:
        session_key = args.ground_truth_session or f"debug/{args.scene}.mp4"
        entries, session = load_ground_truth(args.ground_truth, session_key)
        problems = verify_ground_truth(entries, observations)
        if problems:
            raise GroundTruthError(
                "Die Bewertungen aus '%s' gehoeren nicht zu dieser Lauf-Ausgabe.\n"
                "M3a ordnet nichts zurecht -- pruefe, ob --observations wirklich "
                "der Lauf ist, an dem gesichtet wurde.\n  %s"
                % (session_key, "\n  ".join(problems[:10]))
            )
        human_roles = {t: e["human_role"] for t, e in entries.items()}
        ground_truth = {
            "file": os.path.abspath(args.ground_truth),
            "session": session_key,
            "coverage": session.get("coverage"),
            "source_video": session.get("source_video"),
            "reviewed": len(entries),
            "counts": _count_roles(entries),
            "missing_athletes": len(session.get("missing_athletes", [])),
            "verified": True,
        }
        recorded = (session.get("source_video") or "").strip()
        if recorded and os.path.basename(recorded) != os.path.basename(args.video):
            print(
                f"Hinweis: die Sitzung nennt als Quelle '{recorded}', "
                f"verarbeitet wird '{args.video}'. Die Zuordnung der Tracks ist "
                f"ueber Zeitpunkt und Box geprueft; die Ausschnitte kommen aus "
                f"der hier angegebenen Datei.",
                file=sys.stderr,
            )

    profiles = build_profiles(
        observations, summaries, info.width, info.height, config, human_roles
    )
    profile_seconds = time.perf_counter() - t0

    if not args.quiet:
        stamps = {c.timestamp for p in profiles for c in p.candidates}
        print(
            f"{args.scene}: {len(profiles)} Tracks, "
            f"{sum(1 for p in profiles if p.bib_eligible)} bib_eligible, "
            f"{len(stamps)} Originalframes werden gebraucht.",
            file=sys.stderr,
        )

    writer = CropWriter(directory, config, args.format)
    harvest_stats = harvest_crops(args.video, profiles, config, writer, quiet=args.quiet)

    t1 = time.perf_counter()
    meta = {
        "scene": args.scene,
        "video": os.path.abspath(args.video),
        "observations": os.path.abspath(args.observations),
        "summaries": os.path.abspath(args.summaries),
        "width": info.width,
        "height": info.height,
        "tracks_total": len(profiles),
        "ground_truth": ground_truth or None,
        "first_seen": min((p.first_seen for p in profiles), default=0.0),
        "last_seen": max((p.last_seen for p in profiles), default=0.0),
        "config": {
            "min_height_ratio": config.min_height_ratio,
            "min_height_px": config.min_height_px,
            "min_confidence": config.min_confidence,
            "roles": list(config.roles),
            "candidates_per_track": config.candidates_per_track,
            "ladder": config.ladder,
            "min_spacing": config.min_spacing,
            "margin": config.margin,
            "reject_side_edge": config.reject_side_edge,
        },
    }
    write_tracks(profiles, os.path.join(directory, "tracks.jsonl"), meta)
    write_index(profiles, os.path.join(directory, "index.html"), meta, config)
    overview = write_overview(args.out)
    write_seconds = time.perf_counter() - t1

    report(
        profiles, config, meta, harvest_stats,
        {
            "profiles": profile_seconds,
            "written": writer.written,
            "write": write_seconds,
            "total": time.perf_counter() - started,
        },
    )
    print()
    print(f"Ausschnitte  {directory}")
    print(f"Metadaten    {os.path.join(directory, 'tracks.jsonl')}")
    print(f"Ansicht      {os.path.join(directory, 'index.html')}")
    print(f"Startseite   {overview}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except (VideoError, GroundTruthError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
