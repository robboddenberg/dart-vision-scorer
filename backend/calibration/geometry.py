"""Deterministische WDF-Board-Geometrie und Polar-Mapping (0-%-AI-Zone)."""

from __future__ import annotations

import math

from backend.models import DartScore, ScoreSource

BOARD_SIZE: int = 600
CENTER_XY: tuple[float, float] = (300.0, 300.0)
R_OUTER_PX: float = 250.0
R_OUTER_MM: float = 170.0
ROI_RADIUS_PX: int = 265

# Exakte WDF-/Winmau-Radien in Millimetern
INNER_BULL_MM: float = 6.35
OUTER_BULL_MM: float = 15.9
INNER_SINGLE_MM: float = 99.0
TRIPLE_OUTER_MM: float = 107.0
OUTER_SINGLE_MM: float = 162.0
DOUBLE_OUTER_MM: float = 170.0

# Im Uhrzeigersinn ab 12 Uhr (0.0 Grad), je 18.0 Grad links-inklusiv [start, end)
SEGMENT_ORDER: tuple[int, ...] = (
    20, 1, 18, 4, 13, 6, 10, 15, 2, 17,
    3, 19, 7, 16, 8, 11, 14, 9, 12, 5,
)

# 4 Kalibrier-Anker auf dem aeusseren Double-Ring: 20/1, 6/10, 3/19, 11/14
CALIBRATION_ANCHOR_ANGLES_DEG: tuple[float, float, float, float] = (
    9.0,
    99.0,
    189.0,
    279.0,
)

# Vermessene Standard-Kalibrierung (normierte [0..1]-Koordinaten fuer feste Board-Kamera, 3:4)
DEFAULT_CAMERA_CALIBRATION_NORM: tuple[tuple[float, float], ...] = (
    (0.490661, 0.143396),  # P1: 20 / 1
    (0.834052, 0.438275),  # P2: 6 / 10
    (0.330460, 0.794609),  # P3: 3 / 19
    (0.189655, 0.457682),  # P4: 11 / 14
)


def default_camera_source_points(width: float, height: float) -> list[tuple[float, float]]:
    """Skaliert die vermessene Standard-Kalibrierung exakt auf beliebige Kamera-Aufloesungen."""
    return [
        (round(nx * width, 1), round(ny * height, 1))
        for nx, ny in DEFAULT_CAMERA_CALIBRATION_NORM
    ]


def pixel_to_polar(
    x: float,
    y: float,
    center_xy: tuple[float, float] = CENTER_XY,
    r_outer_px: float = R_OUTER_PX,
) -> tuple[float, float]:
    """Konvertiert normierte Pixel-Koordinaten in (r_mm, theta_deg in [0.0, 360.0))."""
    dx = x - center_xy[0]
    dy = y - center_xy[1]
    r_px = math.hypot(dx, dy)
    if r_px == 0.0:
        return (0.0, 0.0)

    r_mm = (r_px / r_outer_px) * R_OUTER_MM
    theta_deg = math.degrees(math.atan2(dx, -dy)) % 360.0
    if theta_deg >= 360.0 or theta_deg == 0.0:
        theta_deg = 0.0
    return (r_mm, theta_deg)


def angle_to_segment(theta_deg: float) -> int:
    """Ordnet einen Winkel ab 12 Uhr links-inklusiv [start, end) einem Segment zu."""
    normalized = round(theta_deg, 9) % 360.0
    shifted = (normalized + 9.0) % 360.0
    index = int(shifted // 18.0) % len(SEGMENT_ORDER)
    return SEGMENT_ORDER[index]


def point_to_score(
    x: float,
    y: float,
    source: ScoreSource = "vision",
) -> DartScore:
    """Bewertet einen Punkt (x, y) auf dem 600x600-Board deterministisch nach WDF-Norm."""
    r_mm_raw, theta_deg = pixel_to_polar(x, y)
    r_mm = round(r_mm_raw, 9)

    if r_mm <= INNER_BULL_MM:
        return DartScore(segment=25, multiplier=2, points=50, label="Bull", source=source)

    if r_mm <= OUTER_BULL_MM:
        return DartScore(segment=25, multiplier=1, points=25, label="25", source=source)

    if r_mm > DOUBLE_OUTER_MM:
        return DartScore(segment=0, multiplier=0, points=0, label="Miss", source=source)

    segment = angle_to_segment(theta_deg)

    if r_mm <= INNER_SINGLE_MM:
        return DartScore(
            segment=segment,
            multiplier=1,
            points=segment,
            label=f"S{segment}",
            source=source,
        )

    if r_mm <= TRIPLE_OUTER_MM:
        return DartScore(
            segment=segment,
            multiplier=3,
            points=segment * 3,
            label=f"T{segment}",
            source=source,
        )

    if r_mm <= OUTER_SINGLE_MM:
        return DartScore(
            segment=segment,
            multiplier=1,
            points=segment,
            label=f"S{segment}",
            source=source,
        )

    return DartScore(
        segment=segment,
        multiplier=2,
        points=segment * 2,
        label=f"D{segment}",
        source=source,
    )
