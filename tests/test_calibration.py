"""Seam-TDD-Tests fuer backend.calibration (WDF-Geometrie, Homography & ROI)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from backend.calibration.geometry import (
    BOARD_SIZE,
    CALIBRATION_ANCHOR_ANGLES_DEG,
    CENTER_XY,
    R_OUTER_MM,
    R_OUTER_PX,
    ROI_RADIUS_PX,
    SEGMENT_ORDER,
    pixel_to_polar,
    point_to_score,
)
from backend.calibration.homography import CalibrationEngine
from backend.models import BoardPoint


def _xy_from_mm_deg(r_mm: float, theta_deg: float) -> tuple[float, float]:
    r_px = (r_mm / R_OUTER_MM) * R_OUTER_PX
    rad = math.radians(theta_deg)
    x = CENTER_XY[0] + r_px * math.sin(rad)
    y = CENTER_XY[1] - r_px * math.cos(rad)
    return x, y


def test_wdf_constants_and_segment_order() -> None:
    assert BOARD_SIZE == 600
    assert CENTER_XY == (300.0, 300.0)
    assert R_OUTER_PX == 250.0
    assert R_OUTER_MM == 170.0
    assert ROI_RADIUS_PX == 265
    assert list(SEGMENT_ORDER) == [
        20, 1, 18, 4, 13, 6, 10, 15, 2, 17,
        3, 19, 7, 16, 8, 11, 14, 9, 12, 5,
    ]
    assert CALIBRATION_ANCHOR_ANGLES_DEG == (9.0, 99.0, 189.0, 279.0)


def test_pixel_to_polar_cardinals_and_center() -> None:
    assert pixel_to_polar(300.0, 300.0) == (0.0, 0.0)

    r_top, deg_top = pixel_to_polar(300.0, 50.0)
    assert r_top == pytest.approx(170.0, abs=1e-6)
    assert deg_top == pytest.approx(0.0, abs=1e-6)

    r_right, deg_right = pixel_to_polar(550.0, 300.0)
    assert r_right == pytest.approx(170.0, abs=1e-6)
    assert deg_right == pytest.approx(90.0, abs=1e-6)

    r_bottom, deg_bottom = pixel_to_polar(300.0, 550.0)
    assert r_bottom == pytest.approx(170.0, abs=1e-6)
    assert deg_bottom == pytest.approx(180.0, abs=1e-6)

    r_left, deg_left = pixel_to_polar(50.0, 300.0)
    assert r_left == pytest.approx(170.0, abs=1e-6)
    assert deg_left == pytest.approx(270.0, abs=1e-6)


@pytest.mark.parametrize(
    ("r_mm", "expected_segment", "expected_mult", "expected_points", "expected_label"),
    [
        (0.0, 25, 2, 50, "Bull"),
        (6.35, 25, 2, 50, "Bull"),
        (6.36, 25, 1, 25, "25"),
        (15.9, 25, 1, 25, "25"),
        (15.91, 20, 1, 20, "S20"),
        (99.0, 20, 1, 20, "S20"),
        (99.01, 20, 3, 60, "T20"),
        (107.0, 20, 3, 60, "T20"),
        (107.01, 20, 1, 20, "S20"),
        (162.0, 20, 1, 20, "S20"),
        (162.01, 20, 2, 40, "D20"),
        (170.0, 20, 2, 40, "D20"),
        (170.01, 0, 0, 0, "Miss"),
    ],
)
def test_wdf_ring_boundaries_exact(
    r_mm: float,
    expected_segment: int,
    expected_mult: int,
    expected_points: int,
    expected_label: str,
) -> None:
    x, y = _xy_from_mm_deg(r_mm, 0.0)
    score = point_to_score(x, y)
    assert score.segment == expected_segment
    assert score.multiplier == expected_mult
    assert score.points == expected_points
    assert score.label == expected_label


def test_all_twenty_segments_and_left_inclusive_boundaries() -> None:
    for idx, expected_seg in enumerate(SEGMENT_ORDER):
        center_deg = (idx * 18.0) % 360.0
        x, y = _xy_from_mm_deg(103.0, center_deg)
        score = point_to_score(x, y)
        assert score.segment == expected_seg
        assert score.multiplier == 3
        assert score.points == expected_seg * 3

    # Links-inklusive Grenzen [start, end): 351.0 -> 20, 9.0 -> 1, 189.0 -> 19
    x_351, y_351 = _xy_from_mm_deg(120.0, 351.0)
    assert point_to_score(x_351, y_351).segment == 20

    x_3509, y_3509 = _xy_from_mm_deg(120.0, 350.9)
    assert point_to_score(x_3509, y_3509).segment == 5

    x_9, y_9 = _xy_from_mm_deg(120.0, 9.0)
    assert point_to_score(x_9, y_9).segment == 1

    x_89, y_89 = _xy_from_mm_deg(120.0, 8.9)
    assert point_to_score(x_89, y_89).segment == 20

    x_189, y_189 = _xy_from_mm_deg(120.0, 189.0)
    assert point_to_score(x_189, y_189).segment == 19

    x_1889, y_1889 = _xy_from_mm_deg(120.0, 188.9)
    assert point_to_score(x_1889, y_1889).segment == 3


def test_homography_maps_four_anchors_and_warps_frame() -> None:
    engine = CalibrationEngine()
    canonical_targets = engine.canonical_target_points()
    assert len(canonical_targets) == 4

    # Synthetische perspektivische Verschiebung/Skalierung
    shifted_sources = [
        BoardPoint(x=pt.x * 1.15 + 40.0, y=pt.y * 0.92 + 25.0)
        for pt in canonical_targets
    ]
    matrix = engine.compute_homography(shifted_sources)
    assert matrix.shape == (3, 3)

    # Rueckprojektion der 4 Anker muss exakt auf Zielpunkte landen
    for src, dst in zip(shifted_sources, canonical_targets, strict=True):
        vec = matrix @ np.array([src.x, src.y, 1.0], dtype=np.float64)
        px = vec[0] / vec[2]
        py = vec[1] / vec[2]
        assert px == pytest.approx(dst.x, abs=1e-3)
        assert py == pytest.approx(dst.y, abs=1e-3)

    raw_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    warped = engine.warp_frame(raw_frame, matrix)
    assert warped.shape == (600, 600, 3)


def test_homography_rejects_invalid_or_collinear_points() -> None:
    engine = CalibrationEngine()
    with pytest.raises(ValueError):
        engine.compute_homography([BoardPoint(x=0.0, y=0.0)] * 3)

    collinear = [
        BoardPoint(x=10.0, y=10.0),
        BoardPoint(x=20.0, y=20.0),
        BoardPoint(x=30.0, y=30.0),
        BoardPoint(x=40.0, y=40.0),
    ]
    with pytest.raises(ValueError):
        engine.compute_homography(collinear)


def test_roi_mask_blocks_surround_and_keeps_board() -> None:
    engine = CalibrationEngine()
    mask = engine.build_roi_mask()
    assert mask.shape == (600, 600)
    assert mask.dtype == np.uint8
    assert mask[300, 300] == 255
    assert mask[50, 300] == 255  # 250 px Abstand (outer double)
    assert mask[35, 300] == 255  # 265 px Abstand (ROI-Rand)
    assert mask[34, 300] == 0    # 266 px Abstand (Surround/LED-Ring)
    assert mask[0, 0] == 0
    assert mask[599, 599] == 0
