"""Seam-TDD-Tests fuer backend.detection (BaseDartDetector & DiffDartDetector)."""

from __future__ import annotations

import cv2
import numpy as np

from backend.calibration.homography import CalibrationEngine
from backend.detection.base import BaseDartDetector
from backend.detection.diff_detector import DiffDartDetector


def _draw_synthetic_dart(
    frame: np.ndarray,
    tip_xy: tuple[int, int],
    tail_xy: tuple[int, int],
) -> None:
    """Zeichnet einen synthetischen Pfeil: schmale Spitze, breiter Flight am Ende."""
    # Schmale Metallspitze + Barrel
    cv2.line(frame, tip_xy, tail_xy, (235, 235, 235), thickness=3)
    # Breiter Flight nahe tail_xy
    cv2.circle(frame, tail_xy, 14, (245, 245, 245), thickness=-1)


def test_diff_detector_implements_base_interface() -> None:
    detector = DiffDartDetector(min_area_px=120.0)
    assert isinstance(detector, BaseDartDetector)


def test_diff_detector_identical_frames_returns_empty() -> None:
    engine = CalibrationEngine()
    roi_mask = engine.build_roi_mask()
    detector = DiffDartDetector(min_area_px=120.0)

    ref = np.full((600, 600, 3), 24, dtype=np.uint8)
    hits = detector.detect(ref, ref.copy(), roi_mask)
    assert hits == []


def test_diff_detector_tip_heuristic_prefers_narrow_tip_over_wide_flight() -> None:
    engine = CalibrationEngine()
    roi_mask = engine.build_roi_mask()
    detector = DiffDartDetector(min_area_px=120.0)

    ref = np.full((600, 600, 3), 20, dtype=np.uint8)
    current = ref.copy()

    # Spitze exakt im T20-Bereich: (300, 148) -> r_px = 152 -> ~103.36 mm (Triple 20)
    # Flight deutlich weiter unten/rechts im Inner Single: (335, 215)
    tip_xy = (300, 148)
    tail_xy = (335, 215)
    _draw_synthetic_dart(current, tip_xy=tip_xy, tail_xy=tail_xy)

    hits = detector.detect(ref, current, roi_mask)
    assert len(hits) == 1
    hit = hits[0]

    dist_to_tip = ((hit.x - tip_xy[0]) ** 2 + (hit.y - tip_xy[1]) ** 2) ** 0.5
    dist_to_tail = ((hit.x - tail_xy[0]) ** 2 + (hit.y - tail_xy[1]) ** 2) ** 0.5
    assert dist_to_tip < dist_to_tail
    assert dist_to_tip < 14.0

    score = engine.point_to_score(hit.x, hit.y)
    assert score.segment == 20
    assert score.multiplier == 3
    assert score.label == "T20"


def test_diff_detector_ignores_surround_outside_roi_and_small_noise() -> None:
    engine = CalibrationEngine()
    roi_mask = engine.build_roi_mask()
    detector = DiffDartDetector(min_area_px=120.0)

    ref = np.full((600, 600, 3), 20, dtype=np.uint8)
    current = ref.copy()

    # Grosse Aenderung ausserhalb der kreisfoermigen ROI-Maske (z. B. Surround-Bereich)
    cv2.rectangle(current, (10, 10), (70, 70), (255, 255, 255), thickness=-1)
    # Winziges Rauschen innerhalb des Boards (unter min_area_px)
    cv2.circle(current, (300, 300), 3, (255, 255, 255), thickness=-1)

    hits = detector.detect(ref, current, roi_mask)
    assert hits == []
