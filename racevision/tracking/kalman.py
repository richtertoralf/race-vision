"""Kalman-Filter fuer das Tracking bewegter Boxen.

Zustandsvektor mit acht Groessen:

    x, y, a, h, vx, vy, va, vh

``x, y`` ist der Mittelpunkt der Box, ``h`` ihre Hoehe und ``a`` das
Seitenverhaeltnis ``w / h``. Das Rauschen waechst mit der Boxhoehe: eine Person
nah an der Kamera bewegt sich im Bild um viele Pixel, eine ferne um wenige.
Genau das ist bei einer frontalen Kameraposition der Normalfall.

Dieses Modell entspricht dem aus SORT und ByteTrack (beide MIT, siehe
``THIRD_PARTY.md``) und ist hier eigenstaendig ausgeschrieben.

**Unterschied zum Original:** dort ist ein Schritt immer *ein Bild*. Die
Uebergangsmatrix hat ``dt = 1`` fest eingebaut, die Geschwindigkeiten sind
Pixel je Bild, und das Prozessrauschen gilt je Bild. Das setzt stillschweigend
voraus, dass alle Bilder denselben Abstand haben.

Hier ist ``dt`` ein Argument und wird in **Sekunden** gemessen. Die
Geschwindigkeiten sind damit Pixel je Sekunde, und das Prozessrauschen waechst
mit dem tatsaechlichen Abstand zweier Beobachtungen. Ein Stream mit
schwankender Bildrate wird dadurch nicht allein wegen des Taktes schlechter
verfolgt.

Damit die Schwellenwerte aus M1 weiter passen, sind die Rauschgewichte
unveraendert die von ByteTrack -- sie gelten dort je Bild bei rund 30 fps und
werden hier ueber ``REFERENCE_FPS`` auf Sekunden umgerechnet.
"""

from __future__ import annotations

import numpy as np
import scipy.linalg

# Bezugstakt, auf den sich die ByteTrack-Rauschgewichte beziehen.
REFERENCE_FPS = 30.0

# Groesster Zeitschritt, der noch vorhergesagt wird. Nach einer laengeren
# Luecke ist die Vorhersage ohnehin wertlos; ein unbegrenztes dt liesse nur die
# Kovarianz explodieren.
MAX_STEP_SECONDS = 2.0


class KalmanFilter:
    """Konstantes Geschwindigkeitsmodell fuer eine Bounding Box, zeitbasiert."""

    def __init__(self, reference_fps: float = REFERENCE_FPS) -> None:
        self._update_mat = np.eye(4, 8)
        self.reference_fps = float(reference_fps)

        # Verhaeltnis von Unsicherheit zu Boxhoehe, je Bild bei reference_fps.
        self._std_weight_position = 1.0 / 20
        self._std_weight_velocity = 1.0 / 160

    # -- Hilfsmittel ----------------------------------------------------------

    @staticmethod
    def _motion_mat(dt: float) -> np.ndarray:
        mat = np.eye(8, 8)
        for i in range(4):
            mat[i, 4 + i] = dt
        return mat

    def _steps(self, dt: float) -> float:
        """Rechnet einen Zeitschritt in 'Bilder bei Bezugstakt' um."""
        return max(0.0, float(dt)) * self.reference_fps

    # -- Filterschritte -------------------------------------------------------

    def initiate(self, measurement: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Erzeugt Zustand und Kovarianz aus einer ersten Messung (x, y, a, h).

        Die Anfangsunsicherheit der Geschwindigkeit ist in Pixeln je **Sekunde**
        angegeben, deshalb der Faktor ``reference_fps``.
        """
        mean = np.r_[measurement, np.zeros(4)]
        height = measurement[3]
        vel = 10 * self._std_weight_velocity * height * self.reference_fps
        std = [
            2 * self._std_weight_position * height,
            2 * self._std_weight_position * height,
            1e-2,
            2 * self._std_weight_position * height,
            vel,
            vel,
            1e-5 * self.reference_fps,
            vel,
        ]
        return mean, np.diag(np.square(std))

    def predict(self, mean: np.ndarray, covariance: np.ndarray, dt: float):
        """Sagt den Zustand ``dt`` Sekunden in die Zukunft voraus."""
        dt = min(max(float(dt), 0.0), MAX_STEP_SECONDS)
        steps = self._steps(dt)
        height = mean[3]

        std_pos = [
            self._std_weight_position * height * steps,
            self._std_weight_position * height * steps,
            1e-2,
            self._std_weight_position * height * steps,
        ]
        std_vel = [
            self._std_weight_velocity * height * steps * self.reference_fps,
            self._std_weight_velocity * height * steps * self.reference_fps,
            1e-5,
            self._std_weight_velocity * height * steps * self.reference_fps,
        ]
        motion_cov = np.diag(np.square(np.r_[std_pos, std_vel]))

        motion_mat = self._motion_mat(dt)
        mean = motion_mat @ mean
        covariance = motion_mat @ covariance @ motion_mat.T + motion_cov
        return mean, covariance

    def multi_predict(self, means: np.ndarray, covariances: np.ndarray, dt: float):
        """Vorhersage fuer mehrere Tracks in einem Schritt, gleiches ``dt``."""
        if len(means) == 0:
            return means, covariances

        dt = min(max(float(dt), 0.0), MAX_STEP_SECONDS)
        steps = self._steps(dt)
        heights = means[:, 3]
        count = len(means)

        std_pos = np.stack([
            self._std_weight_position * heights * steps,
            self._std_weight_position * heights * steps,
            np.full(count, 1e-2),
            self._std_weight_position * heights * steps,
        ], axis=1)
        std_vel = np.stack([
            self._std_weight_velocity * heights * steps * self.reference_fps,
            self._std_weight_velocity * heights * steps * self.reference_fps,
            np.full(count, 1e-5),
            self._std_weight_velocity * heights * steps * self.reference_fps,
        ], axis=1)
        motion_cov = np.square(np.concatenate([std_pos, std_vel], axis=1))

        motion_mat = self._motion_mat(dt)
        means = means @ motion_mat.T
        covariances = (
            motion_mat @ covariances @ motion_mat.T
            + np.array([np.diag(c) for c in motion_cov])
        )
        return means, covariances

    def project(self, mean: np.ndarray, covariance: np.ndarray):
        """Projiziert den Zustand in den Messraum (x, y, a, h)."""
        std = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            1e-1,
            self._std_weight_position * mean[3],
        ]
        innovation_cov = np.diag(np.square(std))

        mean = self._update_mat @ mean
        covariance = self._update_mat @ covariance @ self._update_mat.T
        return mean, covariance + innovation_cov

    def update(self, mean: np.ndarray, covariance: np.ndarray, measurement: np.ndarray):
        """Korrigiert den Zustand mit einer neuen Messung."""
        projected_mean, projected_cov = self.project(mean, covariance)

        chol_factor, lower = scipy.linalg.cho_factor(
            projected_cov, lower=True, check_finite=False
        )
        kalman_gain = scipy.linalg.cho_solve(
            (chol_factor, lower),
            (covariance @ self._update_mat.T).T,
            check_finite=False,
        ).T
        innovation = measurement - projected_mean

        new_mean = mean + innovation @ kalman_gain.T
        new_covariance = covariance - kalman_gain @ projected_cov @ kalman_gain.T
        return new_mean, new_covariance
