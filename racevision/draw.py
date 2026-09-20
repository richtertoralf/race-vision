"""Zeichnet Tracks zur visuellen Kontrolle in ein Bild.

Eingezeichnet werden Box, Track-Kennung, Klasse, Erkennungswahrscheinlichkeit
und -- neu in M2 -- die eingeschaetzte Rolle. Also genau das, was race-vision
tatsaechlich beobachtet. Keine Startnummern, keine Namen, keine Wettkampf- oder
Ergebnisdaten.

    ID 17                  P 103
    person 96 %            person 61 %
    athlete 82 %           unknown

Die Rolle steht in der zweiten Zeile, damit sie sich vom eigentlichen Befund
"da ist eine Person" absetzt: die Klasse bleibt ``person``, die Rolle ist eine
Zusatzbeobachtung. ``unknown`` wird ohne Zahl geschrieben -- eine Prozentzahl
an einem "weiss nicht" waere nur Schein.

Das ``P`` anstelle von ``ID`` markiert einen Track, der nie bestaetigt wurde
(siehe ``tracking/lifecycle.py``). Ein Zeichen genuegt: beim Ansehen soll
sofort auffallen, welche Spuren man ernst nehmen darf -- ohne das Bild mit
weiterem Text zuzustellen.

Das Ergebnis ist ein Entwicklungsartefakt, nicht die Ausgabe des Systems.
"""

from __future__ import annotations

import colorsys
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

# Farbe der Rollenzeile. Bewusst nur drei kraeftige Toene plus Grau.
ROLE_COLORS = {
    "athlete": (32, 32, 32),
    "official": (32, 32, 32),
    "spectator": (32, 32, 32),
    "unknown": (70, 70, 70),
}


@lru_cache(maxsize=8)
def _font(size: int) -> ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=4096)
def track_color(track_id: int) -> tuple[int, int, int]:
    """Gibt jeder Track-Kennung eine eigene, gut unterscheidbare Farbe.

    Der goldene Schnitt als Schrittweite auf dem Farbkreis sorgt dafuer, dass
    aufeinanderfolgende Kennungen moeglichst weit auseinanderliegen -- ein
    ID-Wechsel faellt damit sofort auf.
    """
    hue = (track_id * 0.61803398875) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.85, 1.0)
    return int(r * 255), int(g * 255), int(b * 255)


def role_label(role: str | None, score: float | None) -> str:
    """Formuliert die Rollenzeile."""
    if not role or role == "unknown":
        return "unknown"
    if score is None:
        return role
    return f"{role} {score * 100:.0f} %"


def _overlaps(a, b) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _free_slot(
    box_top: float,
    box_bottom: float,
    block_h: float,
    left: float,
    block_w: float,
    image_height: int,
    placed: list,
) -> float:
    """Sucht fuer ein Schild eine Hoehe, an der es kein anderes verdeckt.

    Stehen mehrere Personen dicht beieinander -- im Pulk oder am Ziel -- landen
    ihre Schilder sonst uebereinander und sind beide unlesbar. Genau dann will
    man sie aber lesen.

    Der Reihe nach versucht werden: ueber der Box, im oberen Teil der Box,
    unter der Box, und danach schrittweise weiter nach unten. Findet sich
    nichts, bleibt es beim ersten Platz -- lieber ein verdecktes Schild als
    eines, das quer durchs Bild wandert.
    """
    preferred = box_top - block_h
    candidates = [preferred, box_top, box_bottom]
    candidates += [preferred + step * block_h for step in range(1, 6)]

    for candidate in candidates:
        top = max(0.0, min(candidate, image_height - block_h))
        rect = (left, top, left + block_w, top + block_h)
        if not any(_overlaps(rect, other) for other in placed):
            return top
    return max(0.0, min(preferred, image_height - block_h))


def draw_tracks(
    image: np.ndarray,
    observations,
    timestamp: float | None = None,
    frame_index: int | None = None,
    roles: dict | None = None,
    states: dict | None = None,
) -> np.ndarray:
    """Zeichnet die Beobachtungen eines Bildes ein und liefert ein neues Bild.

    ``roles`` ordnet einer Track-Kennung ein Paar ``(rolle, score)`` zu. Fehlt
    der Eintrag, wird nur die Kennung beschriftet.

    ``states`` ordnet einer Kennung zu, ob der Track bestaetigt wurde. Gemeint
    ist der **Endzustand** des Tracks, nicht der Zustand in diesem Bild: die
    Frage beim Ansehen lautet "war diese Spur je eine Beobachtung?", und die
    laesst sich nur am fertigen Track beantworten. Fehlt der Eintrag, wird die
    Kennung wie bestaetigt dargestellt.
    """
    canvas = Image.fromarray(np.ascontiguousarray(image))
    draw = ImageDraw.Draw(canvas)

    width, height = canvas.size
    scale = max(1.0, height / 720.0)
    label_size = int(15 * scale)
    line_width = max(2, int(2 * scale))
    font = _font(label_size)

    # Erst alle Boxen, dann alle Schilder: sonst verdeckt ein Schild die Box
    # des Nachbarn.
    for obs in observations:
        x1, y1, x2, y2 = (float(v) for v in obs.bbox)
        draw.rectangle((x1, y1, x2, y2), outline=track_color(obs.track_id),
                       width=line_width)

    pad = max(2, int(3 * scale))
    placed: list[tuple[float, float, float, float]] = []

    # Von oben nach unten, damit die Reihenfolge nicht von der Track-Nummer
    # abhaengt und zwischen zwei Bildern stabil bleibt.
    for obs in sorted(observations, key=lambda o: (o.bbox[1], o.bbox[0])):
        x1, y1, x2, y2 = (float(v) for v in obs.bbox)
        color = track_color(obs.track_id)

        prefix = "ID" if states is None or states.get(obs.track_id, True) else "P"
        lines = [f"{prefix} {obs.track_id} · {obs.cls} {obs.confidence * 100:.0f} %"]
        entry = roles.get(obs.track_id) if roles else None
        if entry is not None:
            lines.append(role_label(entry[0], entry[1]))

        widths, heights = [], []
        for text in lines:
            tx0, ty0, tx1, ty1 = draw.textbbox((0, 0), text, font=font)
            widths.append(tx1 - tx0)
            heights.append(ty1 - ty0)
        block_w = max(widths) + 2 * pad
        line_h = max(heights) + pad
        block_h = line_h * len(lines) + pad

        left = min(max(0.0, x1), max(0.0, width - block_w))
        top = _free_slot(y1, y2, block_h, left, block_w, height, placed)
        placed.append((left, top, left + block_w, top + block_h))

        draw.rectangle((left, top, left + block_w, top + block_h), fill=color)
        for i, text in enumerate(lines):
            tx0, ty0, _, _ = draw.textbbox((0, 0), text, font=font)
            fill = (0, 0, 0)
            if i == 1 and entry is not None:
                fill = ROLE_COLORS.get(entry[0], (32, 32, 32))
            draw.text(
                (left + pad - tx0, top + pad + i * line_h - ty0),
                text, fill=fill, font=font,
            )

    if timestamp is not None:
        info = f"t = {timestamp:8.2f} s"
        if frame_index is not None:
            info += f"   Bild {frame_index}"
        info += f"   Tracks {len(observations)}"
        small = _font(int(14 * scale))
        tx0, ty0, tx1, ty1 = draw.textbbox((0, 0), info, font=small)
        pad = max(3, int(4 * scale))
        draw.rectangle(
            (0, 0, tx1 - tx0 + 2 * pad, ty1 - ty0 + 2 * pad), fill=(0, 0, 0)
        )
        draw.text((pad - tx0, pad - ty0), info, fill=(255, 255, 255), font=small)

    return np.asarray(canvas)
