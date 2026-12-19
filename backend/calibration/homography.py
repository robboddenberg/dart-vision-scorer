"""4-Punkt-Homography, Frame-Entzerrung und kreisfoermige ROI-Maske."""

from __future__ import annotations

import math
from itertools import combinations

import cv2
import numpy as np
from numpy.typing import NDArray

from backend.calibration.geometry import (
    BOARD_SIZE,
    CALIBRATION_ANCHOR_ANGLES_DEG,
    CENTER_XY,
    R_OUTER_PX,
    ROI_RADIUS_PX,
    pixel_to_polar,
    point_to_score,
)
from backend.models import BoardPoint, DartScore, ScoreSource


class CalibrationEngine:
    """Berechnet Homography-Matrizen, entzerrt Kamera-Frames und maskiert den Surround."""

    def __init__(
        self,
        board_size: int = BOARD_SIZE,
        r_outer_px: float = R_OUTER_PX,
        roi_radius_px: int = ROI_RADIUS_PX,
    ) -> None:
        self.board_size = board_size
        self.r_outer_px = r_outer_px
        self.roi_radius_px = roi_radius_px
        self.center_xy: tuple[float, float] = (board_size / 2.0, board_size / 2.0)

    def canonical_target_points(self) -> list[BoardPoint]:
        """Liefert die 4 Zielpunkte auf dem aeusseren Double-Ring (20/1, 6/10, 3/19, 11/14)."""
        cx, cy = self.center_xy
        targets: list[BoardPoint] = []
        for angle_deg in CALIBRATION_ANCHOR_ANGLES_DEG:
            rad = math.radians(angle_deg)
            tx = cx + self.r_outer_px * math.sin(rad)
            ty = cy - self.r_outer_px * math.cos(rad)
            targets.append(BoardPoint(x=tx, y=ty))
        return targets

    def compute_homography(self, source_points: list[BoardPoint]) -> NDArray[np.float64]:
        """Berechnet die 3x3-Homography-Matrix aus 4 nicht-kollinearen Kalibrierpunkten."""
        if len(source_points) != 4:
            raise ValueError(
                f"Exakt 4 Kalibrierpunkte erforderlich, erhalten: {len(source_points)}."
            )

        for p1, p2, p3 in combinations(source_points, 3):
            area2 = abs(
                (p2.x - p1.x) * (p3.y - p1.y) - (p3.x - p1.x) * (p2.y - p1.y)
            )
            if area2 < 1e-3:
                raise ValueError("Kalibrierpunkte duerfen nicht kollinear oder identisch sein.")

        src = np.array([[p.x, p.y] for p in source_points], dtype=np.float32)
        dst = np.array(
            [[p.x, p.y] for p in self.canonical_target_points()],
            dtype=np.float32,
        )
        matrix = cv2.getPerspectiveTransform(src, dst)
        matrix_f64 = np.asarray(matrix, dtype=np.float64)
        if not np.all(np.isfinite(matrix_f64)):
            raise ValueError("Homography-Matrix ist numerisch instabil.")
        return matrix_f64

    def warp_frame(
        self,
        frame: NDArray[np.uint8],
        homography: NDArray[np.float64],
    ) -> NDArray[np.uint8]:
        """Entzerrt ein Kamera-Frame per Homography-Matrix auf 600x600 px."""
        warped = cv2.warpPerspective(
            frame,
            homography,
            (self.board_size, self.board_size),
        )
        return np.asarray(warped, dtype=np.uint8)

    def build_roi_mask(
        self,
        board_size: int | None = None,
        roi_radius_px: int | None = None,
    ) -> NDArray[np.uint8]:
        """Erzeugt eine exakte kreisfoermige ROI-Maske gegen Winmau-Surround und LED-Ring."""
        size = self.board_size if board_size is None else board_size
        radius = self.roi_radius_px if roi_radius_px is None else roi_radius_px
        cx = size / 2.0
        cy = size / 2.0
        yy, xx = np.ogrid[:size, :size]
        dist_sq = (xx - cx) ** 2 + (yy - cy) ** 2
        mask = np.where(dist_sq <= radius**2, 255, 0).astype(np.uint8)
        return mask

    def pixel_to_polar(self, x: float, y: float) -> tuple[float, float]:
        """Delegiert an die deterministische WDF-Polar-Umrechnung."""
        return pixel_to_polar(x, y, center_xy=CENTER_XY, r_outer_px=self.r_outer_px)

    def point_to_score(self, x: float, y: float, source: ScoreSource = "vision") -> DartScore:
        """Delegiert an die deterministische WDF-Trefferbewertung."""
        return point_to_score(x, y, source=source)
