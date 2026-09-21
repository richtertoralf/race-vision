#!/usr/bin/env python3
"""M3a-Ergebnisse eines Laufs -- ausschließlich lesend.

Drei Aussagen, die nicht dasselbe sind (``docs/BIB_CANDIDATES.md``)::

    Athlet          automatische Rollenbewertung, keine bestaetigte Teilnahme
    BIB-Kandidat    die Person ist groß genug, dass ein Leseversuch Sinn ergäbe
    BIB erkannt     eine Startnummer wurde tatsächlich gelesen

race-vision leistet heute die ersten beiden. **BIB Localization und BIB
Recognition gibt es noch nicht**, und damit gibt es keine Startnummer und keine
Recognition-Evidence -- nirgends in den Artefakten, in keinem Lauf.

Dieses Modul stellt deshalb ausschließlich die *M3a-Eignung* bereit: Kandidaten­
frames und ihren Auswahlscore. Dieser Score ist ``Größe × Qualität × Schärfe``
des Bildausschnitts. Er sagt, wie brauchbar ein Bild für einen späteren
Leseversuch ist -- er sagt **nichts** darüber, ob eine Nummer da ist, welche,
und wie sicher. Er wird deshalb nirgends als BIB-Confidence ausgegeben, und
die Oberfläche beschriftet ihn als das, was er ist.

Platz für später
----------------

Jeder Datensatz führt ein Feld ``recognition``. Es ist heute immer ``None``,
weil nichts es füllt. Die bisherigen Feldnamen sind Platzhalter, kein
öffentlicher Recognition-Vertrag. Eine spätere Anzeige benötigt einen Adapter
für echte BIB-Beobachtungen mit Medienzeit, Positionen und numerischen Scores.
Numerische Aggregation gehört zum künftigen Vision-Kern; Akzeptanzschwellen,
Startlistenabgleich und Produktionsentscheidungen gehören zu Consumern.

Wie bei ``groundtruth.TrackData`` gilt: die automatischen Dateien werden nur
gelesen, nie geschrieben.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

#: Reihenfolge der Analysebins aus M3a. Beobachtungsbereiche, keine Schwellen.
SIZE_BINS = ("<5%", "5-10%", "10-20%", "20-30%", "30-50%", ">50%")

#: Kennzeichnung jedes Datensatzes. Solange nur M3a existiert, ist es der
#: einzige Wert -- die Oberfläche entscheidet daran, welche Beschriftung sie
#: setzt, und kann eine echte Erkennung nicht mit einer Eignung verwechseln.
KIND_CANDIDATE = "m3a_candidate"

#: Die Felder, an denen ein späterer echter Erkennungsdatensatz erkennbar ist.
#: Hier dienen sie nur der Abgrenzung: was so aussieht, ist keine M3a-Eignung.
RECOGNITION_FIELDS = ("track_id", "source_pts", "bib", "evidence")

#: Was ein Track zum Zeitpunkt *t* über seine BIB-Eignung sagt.
#:
#: ``aus``        M3a hat den Track nicht betrachtet.
#: ``wartet``     betrachtet, aber bis hierher kein Kandidatenframe.
#: ``kandidat``   mindestens ein Kandidat liegt vor; ``m3a_scores`` ist der Verlauf.
#: ``verworfen``  der Track ist vorbei und hat es nie zu einem Kandidaten gebracht.
STAGES = ("aus", "wartet", "kandidat", "verworfen")


def describes_recognition(row: dict) -> bool:
    """Sieht der Datensatz nach einer gelesenen Startnummer aus?

    Gemeint ist die Abgrenzung, nicht die Verarbeitung. Solange es keine
    Erkennung gibt, darf so etwas in einer M3a-Datei nicht vorkommen; träfe es
    doch ein -- etwa weil ein späterer Lauf beide Dinge in dieselbe Datei
    schreibt --, wäre es als Eignung dargestellt schlicht falsch. Solche Zeilen
    werden deshalb übergangen, nicht umgedeutet.
    """
    return any(field in row for field in ("bib", "bib_number", "bib_text", "evidence"))


def _float_or_none(value) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _normalise(row: dict) -> dict:
    """Eine Zeile aus ``tracks.jsonl`` auf das, was die Sichtung braucht.

    Bewusst eine enge Auswahl: was hier nicht steht, kann die Oberfläche auch
    nicht versehentlich als Startnummer ausgeben.
    """
    reached = row.get("size_bin_first_reached") or {}
    bins = []
    for name in SIZE_BINS:
        when = _float_or_none(reached.get(name))
        if when is not None:
            bins.append([name, when])

    candidates = []
    for candidate in row.get("candidates") or []:
        when = _float_or_none(candidate.get("timestamp"))
        if when is None:
            continue
        candidates.append(
            {
                "t": when,
                "m3a_score": float(candidate.get("score", 0.0)),
                "size_bin": candidate.get("size_bin", ""),
                "height_px": float(candidate.get("person_height_px", 0.0)),
            }
        )
    candidates.sort(key=lambda c: c["t"])

    source = row.get("selection_source")
    return {
        "track_id": int(row["track_id"]),
        "considered": source is not None,
        "selection_source": source,
        "eligible": bool(row.get("bib_eligible")),
        "reason": str(row.get("bib_reason", "")),
        "first_seen": _float_or_none(row.get("first_seen")),
        "last_seen": _float_or_none(row.get("last_seen")),
        "usable_first": _float_or_none(row.get("usable_first")),
        "usable_last": _float_or_none(row.get("usable_last")),
        "bins": bins,
        "candidates": candidates,
    }


def at_time(track: dict, t: float) -> dict:
    """Der Stand eines Tracks zum Videozeitpunkt ``t`` -- nie ein späterer.

    Gefiltert wird auf der Quellzeitachse, derselben, auf der die Beobachtungen
    und die M3a-Kandidaten liegen. Verglichen wird mit ``<=``: in genau dem
    Bild, in dem ein Kandidat liegt, ist er auch zu sehen.

    Das ist der eigentliche Zweck dieses Moduls. Die Datei beschreibt den
    **fertigen** Track -- vier Kandidaten, der beste mit 91 %. Beim Ansehen darf
    davon nur zu sehen sein, was zur laufenden Sekunde schon feststand; sonst
    zeigte die Sichtung eine Sicherheit, die an dieser Stelle niemand hatte.

    Auch das Endurteil -- ``nicht geeignet`` samt Grund -- steht erst fest, wenn
    der Track vorbei ist. Vorher wäre es eine Behauptung über Bilder, die noch
    kommen.
    """
    scores = [c["m3a_score"] for c in track["candidates"] if c["t"] <= t]
    size_bin = None
    for name, when in track["bins"]:
        if when <= t:
            size_bin = name

    last_seen = track["last_seen"]
    over = last_seen is not None and t > last_seen

    if not track["considered"]:
        stage = "verworfen" if over else "aus"
    elif scores:
        stage = "kandidat"
    elif over:
        stage = "verworfen"
    else:
        stage = "wartet"

    return {
        # Nie "recognition": was hier steht, ist eine Eignung.
        "kind": KIND_CANDIDATE,
        "track_id": track["track_id"],
        "stage": stage,
        "considered": track["considered"],
        "size_bin": size_bin,
        "m3a_scores": scores,
        "candidate_total": len(track["candidates"]),
        # Der Grund gehört zum Endurteil und wird mit ihm sichtbar.
        "reason": track["reason"] if stage == "verworfen" else "",
        # Platz für spätere echte Erkennungsergebnisse. Heute füllt sie nichts.
        "recognition": None,
    }


class BibResults:
    """Die M3a-Ausgabe einer Szene, einmal eingelesen."""

    def __init__(self, path: Path):
        self.path = path
        self.meta: dict = {}
        self.tracks: dict[int, dict] = {}
        self.skipped = 0
        self._loaded = False

    def available(self) -> bool:
        return self.path.is_file()

    def load(self) -> "BibResults":
        if self._loaded:
            return self
        self._loaded = True
        if not self.available():
            return self

        first = True
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if first:
                first = False
                if "meta" in row:
                    self.meta = row["meta"]
                    continue
            if "track_id" not in row:
                continue
            if describes_recognition(row):
                # Keine Umdeutung: eine gelesene Nummer ist keine Eignung.
                self.skipped += 1
                continue
            track = _normalise(row)
            self.tracks[track["track_id"]] = track
        return self

    def view(self, t: float, active_ids) -> dict:
        """Was an der Stelle ``t`` zu sehen ist.

        ``active``  die gerade sichtbaren Tracks, für die Anzeige am Track.
        ``history`` alle bis hierher aufgetretenen betrachteten Tracks, jüngste
                    zuerst -- das Feld unterhalb des Videos.
        """
        self.load()
        active = {}
        for track_id in active_ids:
            track = self.tracks.get(int(track_id))
            if track is not None:
                active[str(track_id)] = at_time(track, t)

        history = []
        for track in self.tracks.values():
            first_seen = track["first_seen"]
            if not track["considered"] or first_seen is None or first_seen > t:
                continue
            row = at_time(track, t)
            row["first_seen"] = first_seen
            history.append(row)
        history.sort(key=lambda row: (-row["first_seen"], row["track_id"]))
        return {"active": active, "history": history}


class BibLibrary:
    """Findet die M3a-Ausgabe zu einem Debugvideo und hält sie vor.

    Erwartet wird der Aufbau, den ``racevision.m3a`` schreibt::

        <verzeichnis>/<szene>/tracks.jsonl

    Die Szene ist der Dateiname des Debugvideos ohne Endung. Das Verzeichnis
    wird ausdrücklich übergeben (``--m3a``); es wird **nicht** in
    Nachbarverzeichnissen gesucht. Fehlt es, fehlt der ganze Bereich -- der
    Normalfall, solange kein M3a-Lauf vorliegt, und kein Fehler.
    """

    def __init__(self, root: Path | None):
        self.root = Path(root) if root else None
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[tuple, BibResults]] = {}

    def path_for(self, scene: str) -> Path | None:
        if self.root is None or not scene:
            return None
        # Kein Pfadausbruch über einen Szenennamen aus der Anfrage.
        if scene != Path(scene).name or scene in (".", ".."):
            return None
        return self.root / scene / "tracks.jsonl"

    def results(self, scene: str) -> BibResults | None:
        path = self.path_for(scene)
        if path is None:
            return None
        try:
            info = path.stat()
            token = (info.st_mtime_ns, info.st_size)
        except OSError:
            return None

        with self._lock:
            cached = self._cache.get(scene)
            if cached and cached[0] == token:
                return cached[1]

        results = BibResults(path).load()
        with self._lock:
            self._cache[scene] = (token, results)
            while len(self._cache) > 8:
                self._cache.pop(next(iter(self._cache)))
        return results
