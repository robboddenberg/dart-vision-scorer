"""MVP-Differenzdetektor per cv2.absdiff und Kontur-Hauptachse (Spitze vs. Flight)."""

from __future__ import annotations

import cv2
import numpy as np
from numpy.typing import NDArray

from backend.calibration.geometry import pixel_to_polar
from backend.detection.base import BaseDartDetector
from backend.models import NormalizedHit


class DiffDartDetector(BaseDartDetector):
    """Erkennt neue Pfeile per Frame-Differenz und schmaler Spitzen-Heuristik."""

    def __init__(
        self,
        min_area_px: float = 120.0,
        diff_threshold: int = 28,
        morph_kernel_size: int = 5,
    ) -> None:
        self.min_area_px = min_area_px
        self.diff_threshold = diff_threshold
        self.morph_kernel_size = morph_kernel_size

    def detect(
        self,
        ref_frame: NDArray[np.uint8],
        current_frame: NDArray[np.uint8],
        roi_mask: NDArray[np.uint8],
    ) -> list[NormalizedHit]:
        """Isoliert die groesste neue Kontur in der ROI und schaetzt die Pfeilspitze."""
        diff = cv2.absdiff(ref_frame, current_frame)
        diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY) if diff.ndim == 3 else diff

        masked = cv2.bitwise_and(diff_gray, roi_mask)
        blurred = cv2.GaussianBlur(masked, (3, 3), 0)
        _, binary = cv2.threshold(blurred, self.diff_threshold, 255, cv2.THRESH_BINARY)

        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (self.morph_kernel_size, self.morph_kernel_size),
        )
        closed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        valid = [c for c in contours if cv2.contourArea(c) >= self.min_area_px]
        if not valid:
            return []

        largest = max(valid, key=cv2.contourArea)
        area = float(cv2.contourArea(largest))
        tip_x, tip_y = self._estimate_tip_from_contour(np.asarray(largest, dtype=np.int32))

        r_mm, theta_deg = pixel_to_polar(tip_x, tip_y)
        confidence = min(1.0, max(0.25, area / 1500.0))
        return [
            NormalizedHit(
                r=r_mm,
                theta=theta_deg,
                x=tip_x,
                y=tip_y,
                confidence=round(confidence, 4),
            )
        ]

    def _estimate_tip_from_contour(self, contour: NDArray[np.int32]) -> tuple[float, float]:
        """Schaetzt die Pfeilspitze entlang der Kontur-Hauptachse ueber das schmalere Ende."""
        pts = contour.reshape(-1, 2).astype(np.float64)
        mean = pts.mean(axis=0)
        centered = pts - mean

        cov = np.cov(centered, rowvar=False)
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
        major_axis = eigenvectors[:, int(np.argmax(eigenvalues))]
        minor_axis = np.array([-major_axis[1], major_axis[0]], dtype=np.float64)

        proj_major = centered @ major_axis
        proj_minor = centered @ minor_axis

        t_min = float(proj_major.min())
        t_max = float(proj_major.max())
        span = t_max - t_min
        if span < 1e-6:
            return float(mean[0]), float(mean[1])

        low_mask = proj_major <= (t_min + 0.25 * span)
        high_mask = proj_major >= (t_max - 0.25 * span)

        low_width = self._band_width(proj_minor[low_mask])
        high_width = self._band_width(proj_minor[high_mask])

        if low_width <= high_width:
            tip_region = pts[proj_major <= (t_min + 0.12 * span)]
        else:
            tip_region = pts[proj_major >= (t_max - 0.12 * span)]

        if len(tip_region) == 0:
            return float(mean[0]), float(mean[1])

        tip_xy = tip_region.mean(axis=0)
        return float(tip_xy[0]), float(tip_xy[1])

    @staticmethod
    def _band_width(values: NDArray[np.float64]) -> float:
        if len(values) < 2:
            return float("inf")
        return float(values.max() - values.min())
