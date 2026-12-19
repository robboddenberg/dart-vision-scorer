"""FrameSource-Protokoll, OpenCV-Kameraquelle und gekoppelte Capture-Pipeline."""

from __future__ import annotations

import time
from typing import Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from backend.calibration.homography import CalibrationEngine
from backend.capture.reference_manager import DualReferenceManager
from backend.capture.state_machine import CaptureStateMachine
from backend.detection.base import BaseDartDetector
from backend.models import DartScore, NormalizedHit


class FrameSource(Protocol):
    """Testbares Interface fuer Kamera- oder MJPEG-Frame-Quellen."""

    def read_frame(self) -> NDArray[np.uint8] | None:
        """Liefert das naechste BGR-Frame oder None bei Fehler/Ende."""

    def release(self) -> None:
        """Gibt die Kameraressource sauber frei."""


class OpenCVFrameSource:
    """Kapselt cv2.VideoCapture fuer lokale USB-Webcams und MJPEG-Streams."""

    def __init__(self, source: str | int = 0) -> None:
        parsed: str | int = int(source) if isinstance(source, str) and source.isdigit() else source
        self._cap = cv2.VideoCapture(parsed)

    def read_frame(self) -> NDArray[np.uint8] | None:
        if not self._cap.isOpened():
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return None
        return np.asarray(frame, dtype=np.uint8)

    def release(self) -> None:
        if self._cap.isOpened():
            self._cap.release()


class CapturePipeline:
    """Verbindet Kalibrierung, Dual-Referenz, State Machine und Detektor pro Frame."""

    def __init__(
        self,
        calibration: CalibrationEngine,
        detector: BaseDartDetector,
        state_machine: CaptureStateMachine,
        references: DualReferenceManager,
    ) -> None:
        self.calibration = calibration
        self.detector = detector
        self.state_machine = state_machine
        self.references = references
        self.homography: NDArray[np.float64] | None = None
        self.roi_mask: NDArray[np.uint8] = calibration.build_roi_mask()
        self._prev_frame: NDArray[np.uint8] | None = None
        self.last_warped_frame: NDArray[np.uint8] | None = None

    def set_homography(self, homography: NDArray[np.float64]) -> None:
        self.homography = homography

    def process_frame(
        self,
        raw_frame: NDArray[np.uint8],
        dart_count_in_turn: int,
        timestamp_ms: int | None = None,
    ) -> tuple[str, list[tuple[NormalizedHit, DartScore]]]:
        """Verarbeitet ein Roh-Frame und liefert (state_value, erkannte Treffer)."""
        ts = int(time.monotonic() * 1000) if timestamp_ms is None else timestamp_ms
        if self.homography is not None:
            warped = self.calibration.warp_frame(raw_frame, self.homography)
        else:
            resized = cv2.resize(
                raw_frame,
                (self.calibration.board_size, self.calibration.board_size),
            )
            warped = np.asarray(resized, dtype=np.uint8)

        self.last_warped_frame = warped

        if not self.references.is_initialized:
            self.references.set_empty_ref(warped)
            self._prev_frame = warped.copy()
            return self.state_machine.state.value, []

        prev_frame = self._prev_frame if self._prev_frame is not None else warped
        motion_area = self._changed_area(prev_frame, warped)
        self._prev_frame = warped.copy()

        empty_ref = self.references.empty_board_ref
        prev_dart_ref = self.references.prev_dart_ref
        if empty_ref is None or prev_dart_ref is None:
            return self.state_machine.state.value, []

        diff_to_empty = self._changed_area(empty_ref, warped)
        new_contour_area = self._changed_area(prev_dart_ref, warped)

        transition = self.state_machine.step(
            motion_area_px=motion_area,
            new_contour_area_px=new_contour_area,
            diff_to_empty_px=diff_to_empty,
            timestamp_ms=ts,
            dart_count_in_turn=dart_count_in_turn,
        )

        scored_hits: list[tuple[NormalizedHit, DartScore]] = []
        if transition.action == "score_dart":
            hits = self.detector.detect(prev_dart_ref, warped, self.roi_mask)
            for hit in hits:
                score = self.calibration.point_to_score(hit.x, hit.y, source="vision")
                scored_hits.append((hit, score))
            if hits:
                self.references.update_prev_dart_ref(warped)
        elif transition.action == "board_cleared":
            self.references.reset_to_empty(warped)

        return transition.state.value, scored_hits

    def recalibrate_empty_ref(self) -> bool:
        """Setzt die leere Board-Referenz auf das zuletzt gesehene Board zurueck."""
        if self.last_warped_frame is None:
            return False
        self.references.set_empty_ref(self.last_warped_frame)
        self.state_machine.reset()
        return True

    def _changed_area(
        self,
        frame_a: NDArray[np.uint8],
        frame_b: NDArray[np.uint8],
    ) -> float:
        diff = cv2.absdiff(frame_a, frame_b)
        gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY) if diff.ndim == 3 else diff
        masked = cv2.bitwise_and(gray, self.roi_mask)
        _, binary = cv2.threshold(masked, 28, 255, cv2.THRESH_BINARY)
        return float(cv2.countNonZero(binary))
