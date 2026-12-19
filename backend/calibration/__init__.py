"""Kalibrierungs- und WDF-Geometrie-Modul (0-%-AI-Zone)."""

from backend.calibration.geometry import (
    BOARD_SIZE,
    CALIBRATION_ANCHOR_ANGLES_DEG,
    CENTER_XY,
    DOUBLE_OUTER_MM,
    INNER_BULL_MM,
    INNER_SINGLE_MM,
    OUTER_BULL_MM,
    OUTER_SINGLE_MM,
    R_OUTER_MM,
    R_OUTER_PX,
    ROI_RADIUS_PX,
    SEGMENT_ORDER,
    TRIPLE_OUTER_MM,
    angle_to_segment,
    pixel_to_polar,
    point_to_score,
)
from backend.calibration.homography import CalibrationEngine

__all__ = [
    "BOARD_SIZE",
    "CALIBRATION_ANCHOR_ANGLES_DEG",
    "CENTER_XY",
    "CalibrationEngine",
    "DOUBLE_OUTER_MM",
    "INNER_BULL_MM",
    "INNER_SINGLE_MM",
    "OUTER_BULL_MM",
    "OUTER_SINGLE_MM",
    "R_OUTER_MM",
    "R_OUTER_PX",
    "ROI_RADIUS_PX",
    "SEGMENT_ORDER",
    "TRIPLE_OUTER_MM",
    "angle_to_segment",
    "pixel_to_polar",
    "point_to_score",
]
