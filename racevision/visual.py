"""Visuelle Rolleneinschaetzung aus wenigen guten Crops eines Tracks.

Der Gedanke ist bewusst sparsam: **nicht** jedes Bild klassifizieren. Ein Track
mit 300 Beobachtungen liefert 300-mal fast dasselbe. Drei bis fuenf gute,
zeitlich verteilte Ausschnitte tragen praktisch die gesamte Information -- und
kosten ein Prozent der Rechenzeit.

Verwendet wird SigLIP 2 als Zero-Shot-Klassifikator: das Modell bettet Bild und
Text in denselben Raum ein, und wir fragen, welche Textbeschreibung am besten
passt. Kein eigenes Training.

Lizenz
------

* Code: ``transformers`` (Apache-2.0), Referenzimplementierung Big Vision
  (Apache-2.0).
* Gewichte: ``google/siglip2-base-patch16-224``, auf der Model Card und in den
  Repository-Metadaten als **Apache-2.0** ausgewiesen.

Einzelheiten in ``THIRD_PARTY.md``.

Auswahl der Crops
-----------------

Nicht jeder Ausschnitt taugt. Gesucht werden:

* ausreichend grosse Personen (kleine Boxen sind Matsch),
* scharfe Bilder (Bewegungsunschaerfe ist bei Sportlern die Regel),
* nicht am Bildrand abgeschnittene Boxen,
* Zeitpunkte, die auseinanderliegen -- fuenf Bilder aus derselben Sekunde
  zeigen dieselbe Ansicht.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .roles import ATHLETE, OFFICIAL, ROLES, SPECTATOR, VisualEvidence

DEFAULT_MODEL = "google/siglip2-base-patch16-224"

# Unterhalb dieses rohen Sigmoid-Werts hat das Modell nichts wiedererkannt.
# SigLIP-Werte sind absolut zu lesen: ein passender Prompt liegt deutlich
# darueber, ein unbrauchbarer Ausschnitt bei nahezu null.
MIN_RAW_MATCH = 0.005


def _features(output):
    """Holt den Einbettungsvektor heraus.

    ``transformers`` liefert je nach Version einen Tensor oder ein
    Ausgabeobjekt mit ``pooler_output``.
    """
    return getattr(output, "pooler_output", output)

# Die tatsaechlich verwendeten Prompts. Mehrere je Rolle, weil eine einzelne
# Formulierung zu sehr am Wortlaut haengt. Je Rolle zaehlt der beste Treffer.
PROMPTS: dict[str, tuple[str, ...]] = {
    ATHLETE: (
        "a photo of an athlete competing in a race",
        "a runner racing in a cross country competition",
        "a competitor wearing a race bib number",
        "an athlete in sportswear racing on roller skis",
        "a person running fast in a sports competition",
    ),
    # Diese Prompts haben zwei Umwege gebraucht, beide lehrreich:
    #
    # 1. Die erste Fassung beschrieb Kampfrichter ueber Warnweste,
    #    Schiedsrichter und Dienstjacke. Auf diesem Material traegt das
    #    niemand -- die Helfer stehen in Alltagskleidung an der Strecke.
    #    'official' hat daraufhin auf 240 s Crosslauf kein einziges Mal
    #    gewonnen, echte Kampfrichter kamen als 'spectator' heraus.
    # 2. Die zweite Fassung beschrieb die Taetigkeit und enthielt dabei
    #    "a person working at the finish line of a race". Das beschreibt aber
    #    einen *Ort*, den Sportler genauso einnehmen. In der dichten Szene hat
    #    dieser eine Prompt fuenf Sportler-Tracks nach 'unknown' oder
    #    'official' gezogen.
    #
    # Ein Prompt soll die Rolle beschreiben, nicht den Ort. Wo jemand steht,
    # steht ohnehin schon in den Bewegungsmerkmalen.
    OFFICIAL: (
        "a race official",
        "a volunteer helping at a race",
        "an organiser working at a sports event",
        "a timekeeper at a table with a laptop",
    ),
    SPECTATOR: (
        "a photo of a spectator watching a race",
        "a person in everyday clothes watching from the sideline",
        "a bystander standing in the crowd at a sports event",
        "a person watching a race and taking a photo with a phone",
        "a person standing and watching, not taking part",
    ),
}


@dataclass
class CropConfig:
    """Wann ein Ausschnitt ueberhaupt als Kandidat taugt."""

    min_height: float = 70.0     # Pixel Boxhoehe
    min_width: float = 24.0
    max_edge_overlap: float = 0.10  # Anteil der Box, der ausserhalb liegen darf
    margin: float = 0.12         # Kontext um die Box herum
    size: int = 224              # Kantenlaenge des Modelleingangs
    min_spacing: float = 0.60    # Sekunden zwischen zwei Kandidaten
    max_candidates: int = 12
    crops_per_track: int = 4


# eq=False: zwei Ausschnitte sind dasselbe, wenn es dasselbe Objekt ist. Der
# vom Dataclass erzeugte Feldvergleich wuerde auf das Bild-Array stossen und
# dort abbrechen -- er kommt heute nur deshalb nicht so weit, weil sich die
# Zeitstempel unterscheiden. Darauf soll die Auswahl nicht angewiesen sein.
@dataclass(eq=False)
class CropCandidate:
    """Ein moeglicher Ausschnitt eines Tracks."""

    timestamp: float
    image: np.ndarray   # (size, size, 3) uint8, RGB
    box_height: float
    sharpness: float
    quality: float = 0.0
    fields: dict = field(default_factory=dict)


def sharpness(image: np.ndarray) -> float:
    """Varianz des Laplace-Operators -- das uebliche Mass fuer Bildschaerfe.

    Gerechnet auf einem stark verkleinerten Graubild: es geht um die
    Groessenordnung, nicht um den exakten Wert.
    """
    gray = image.astype(np.float32).mean(axis=2)
    if gray.shape[0] > 96:
        step = max(1, gray.shape[0] // 96)
        gray = gray[::step, ::step]
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    laplace = (
        -4.0 * gray[1:-1, 1:-1]
        + gray[:-2, 1:-1] + gray[2:, 1:-1]
        + gray[1:-1, :-2] + gray[1:-1, 2:]
    )
    return float(laplace.var())


def _resize_nearest(image: np.ndarray, size: int) -> np.ndarray:
    rows = (np.arange(size) * image.shape[0] / size).astype(np.int32)
    cols = (np.arange(size) * image.shape[1] / size).astype(np.int32)
    rows = np.clip(rows, 0, image.shape[0] - 1)
    cols = np.clip(cols, 0, image.shape[1] - 1)
    return image[rows][:, cols]


def extract_crop(
    image: np.ndarray, bbox, config: CropConfig | None = None
) -> np.ndarray | None:
    """Schneidet eine Person quadratisch mit Kontext aus.

    Quadratisch, weil der Modelleingang quadratisch ist. Statt die Person zu
    stauchen oder graue Balken anzusetzen, wird seitlich echter Bildinhalt
    dazugenommen -- am Bildrand notfalls weniger.
    """
    cfg = config or CropConfig()
    height, width = image.shape[:2]
    x1, y1, x2, y2 = (float(v) for v in bbox)

    box_w, box_h = x2 - x1, y2 - y1
    if box_w <= 1 or box_h <= 1:
        return None

    pad_x, pad_y = box_w * cfg.margin, box_h * cfg.margin
    x1, x2 = x1 - pad_x, x2 + pad_x
    y1, y2 = y1 - pad_y, y2 + pad_y

    # Auf ein Quadrat erweitern, moeglichst mit echtem Bildinhalt.
    side = max(x2 - x1, y2 - y1)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    x1, x2 = cx - side / 2, cx + side / 2
    y1, y2 = cy - side / 2, cy + side / 2

    ix1 = int(max(0, round(x1)))
    iy1 = int(max(0, round(y1)))
    ix2 = int(min(width, round(x2)))
    iy2 = int(min(height, round(y2)))
    if ix2 - ix1 < 8 or iy2 - iy1 < 8:
        return None

    crop = image[iy1:iy2, ix1:ix2]
    return _resize_nearest(np.ascontiguousarray(crop), cfg.size)


def consider_crop(
    record,
    image: np.ndarray,
    bbox,
    timestamp: float,
    config: CropConfig | None = None,
) -> bool:
    """Prueft eine Beobachtung als Crop-Kandidat und merkt sie ggf. vor.

    Laeuft im Takt der Erkennung mit, muss also billig bleiben: die teuren
    Schritte stehen hinter den Groessen- und Abstandspruefungen.
    """
    cfg = config or CropConfig()
    x1, y1, x2, y2 = (float(v) for v in bbox)
    box_w, box_h = x2 - x1, y2 - y1
    if box_h < cfg.min_height or box_w < cfg.min_width:
        return False

    height, width = image.shape[:2]
    outside = (
        max(0.0, -x1) + max(0.0, x2 - width)
    ) / box_w + (
        max(0.0, -y1) + max(0.0, y2 - height)
    ) / box_h
    if outside > cfg.max_edge_overlap:
        return False

    if record.crops and timestamp - record.crops[-1].timestamp < cfg.min_spacing:
        return False

    crop = extract_crop(image, bbox, cfg)
    if crop is None:
        return False

    sharp = sharpness(crop)
    candidate = CropCandidate(
        timestamp=float(timestamp),
        image=crop,
        box_height=box_h,
        sharpness=sharp,
        # Grosse und scharfe Ausschnitte zuerst. Die Wurzel daempft den
        # Schaerfewert, der ueber mehrere Groessenordnungen streut.
        quality=min(1.0, box_h / 220.0) * float(np.sqrt(max(sharp, 0.0))),
    )
    record.crops.append(candidate)

    if len(record.crops) > cfg.max_candidates:
        # Den schlechtesten Kandidaten aufgeben, aber nie den aeltesten oder
        # juengsten: die zeitliche Spanne soll erhalten bleiben.
        middle = record.crops[1:-1]
        worst = min(range(len(middle)), key=lambda i: middle[i].quality)
        del record.crops[worst + 1]
    return True


def select_crops(
    candidates: list[CropCandidate], count: int = 4
) -> list[CropCandidate]:
    """Waehlt wenige, zeitlich verteilte und moeglichst gute Ausschnitte.

    Die Trackdauer wird in ``count`` gleich lange Abschnitte geteilt; aus jedem
    kommt der beste Kandidat. Damit stammen die Crops garantiert aus
    verschiedenen Momenten und nicht alle aus derselben Sekunde.
    """
    if not candidates:
        return []
    if len(candidates) <= count:
        return list(candidates)

    first = candidates[0].timestamp
    last = candidates[-1].timestamp
    span = max(1e-6, last - first)

    buckets: dict[int, CropCandidate] = {}
    for candidate in candidates:
        slot = min(count - 1, int((candidate.timestamp - first) / span * count))
        best = buckets.get(slot)
        if best is None or candidate.quality > best.quality:
            buckets[slot] = candidate

    chosen = [buckets[k] for k in sorted(buckets)]
    if len(chosen) < count:
        rest = sorted(
            (c for c in candidates if c not in chosen),
            key=lambda c: c.quality,
            reverse=True,
        )
        chosen.extend(rest[: count - len(chosen)])
        chosen.sort(key=lambda c: c.timestamp)
    return chosen


class RoleClassifier:
    """Zero-Shot-Rolleneinschaetzung mit SigLIP 2.

    SigLIP bewertet jedes Bild-Text-Paar **einzeln** mit einer Sigmoid-Funktion,
    nicht als Softmax ueber alle Texte. Der rohe Wert ist damit als "passt das?"
    lesbar. Fuer den Vergleich der Rollen untereinander wird anschliessend
    normiert -- und genau deshalb heisst das Ergebnis Score und nicht
    Wahrscheinlichkeit.
    """

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL,
        device: str = "cpu",
        threads: int | None = None,
        prompts: dict[str, tuple[str, ...]] | None = None,
        batch_size: int = 8,
    ) -> None:
        import torch
        from transformers import AutoModel, AutoProcessor

        if threads:
            torch.set_num_threads(int(threads))

        self.model_id = model_id
        self.device = torch.device(device)
        self.prompts = prompts or PROMPTS
        self.batch_size = int(batch_size)
        self.crops_seen = 0
        self.seconds = 0.0

        self.model = AutoModel.from_pretrained(model_id)
        self.model.eval()
        self.model.to(self.device)

        processor = AutoProcessor.from_pretrained(model_id)
        self._roles: list[str] = []
        texts: list[str] = []
        for role in ROLES:
            for text in self.prompts.get(role, ()):
                self._roles.append(role)
                texts.append(text)

        # SigLIP erwartet auf 64 Token aufgefuellte Eingaben.
        tokens = processor(
            text=texts, padding="max_length", max_length=64, truncation=True,
            return_tensors="pt",
        )
        with torch.inference_mode():
            embeddings = _features(
                self.model.get_text_features(
                    input_ids=tokens["input_ids"].to(self.device)
                )
            )
        self._text = embeddings / embeddings.norm(dim=-1, keepdim=True)
        # Die Textseite wird nur einmal gebraucht; das spart rund die Haelfte
        # des Speichers (der Wortschatz des Textmodells ist gross).
        self.model.text_model = None

    def _preprocess(self, crops: list[np.ndarray]):
        import torch

        batch = np.stack(crops)  # (B, S, S, 3) uint8
        tensor = torch.from_numpy(batch).to(self.device)
        tensor = tensor.permute(0, 3, 1, 2).float().div_(255.0)
        # image_mean = image_std = 0.5  ->  [-1, 1]
        return tensor.sub_(0.5).div_(0.5)

    def classify(self, crops: list[np.ndarray]) -> VisualEvidence:
        """Bewertet die Ausschnitte eines Tracks und mittelt ueber sie."""
        import time

        import torch

        if not crops:
            return VisualEvidence(scores={}, raw={}, crops=0, strength=0.0)

        started = time.perf_counter()
        per_crop: list[np.ndarray] = []
        with torch.inference_mode():
            for start in range(0, len(crops), self.batch_size):
                chunk = crops[start : start + self.batch_size]
                features = _features(
                    self.model.get_image_features(
                        pixel_values=self._preprocess(chunk)
                    )
                )
                features = features / features.norm(dim=-1, keepdim=True)
                logits = (
                    features @ self._text.T
                ) * self.model.logit_scale.exp() + self.model.logit_bias
                per_crop.append(torch.sigmoid(logits).cpu().numpy())
        self.seconds += time.perf_counter() - started
        self.crops_seen += len(crops)

        probabilities = np.concatenate(per_crop, axis=0)  # (N, prompts)

        raw: dict[str, float] = {}
        for role in ROLES:
            columns = [i for i, r in enumerate(self._roles) if r == role]
            # Je Crop der beste Prompt dieser Rolle, dann ueber die Crops mitteln.
            raw[role] = float(probabilities[:, columns].max(axis=1).mean())

        total = sum(raw.values())
        scores = (
            {role: value / total for role, value in raw.items()}
            if total > 0
            else {role: 1.0 / len(ROLES) for role in ROLES}
        )

        ranked = sorted(scores.values(), reverse=True)
        margin = ranked[0] - ranked[1] if len(ranked) > 1 else 0.0

        # Drei Bedingungen muessen zusammenkommen, damit die Bildaussage etwas
        # wert ist:
        #
        # 1. Das Modell muss ueberhaupt etwas wiedererkennen. Auf Rauschen oder
        #    einem verwischten Fleck liegen alle Sigmoid-Werte nahe null -- die
        #    Normierung macht daraus trotzdem eine klare Verteilung. Ohne diese
        #    Schranke wuerde aus einem unbrauchbaren Ausschnitt eine sichere
        #    Aussage.
        # 2. Eine Rolle muss vorn liegen; ein Gleichstand ist keine Evidenz.
        # 3. Mehr als ein Ausschnitt ist belastbarer als einer.
        level = max(0.0, min(1.0, (max(raw.values()) - MIN_RAW_MATCH) / 0.08))
        separation = max(0.0, min(1.0, (margin - 0.04) / 0.30))
        coverage = 0.7 + 0.1 * min(len(crops), 3)
        strength = min(1.0, level * separation * coverage)
        return VisualEvidence(
            scores=scores, raw=raw, crops=len(crops), strength=strength
        )
