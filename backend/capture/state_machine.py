"""Explizite State Machine fuer Dart-Erkennung, Bounce-Out- und Hand-Filter."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

StateAction = Literal[
    "none",
    "score_dart",
    "ignore_bounce_out",
    "hand_detected",
    "board_cleared",
]


class CaptureState(StrEnum):
    """Zustaende der deterministischen Erkennungs-Pipeline."""

    IDLE = "IDLE"
    MOTION_DETECTED = "MOTION_DETECTED"
    SETTLING = "SETTLING"
    SCORING = "SCORING"
    AWAITING_CLEAR = "AWAITING_CLEAR"


class StateTransition(BaseModel):
    """Ergebnis eines deterministischen State-Machine-Schritts."""

    state: CaptureState
    previous_state: CaptureState
    action: StateAction
    timestamp_ms: int


class CaptureStateMachine:
    """Verwaltet Wurf-Erkennung, Beruhigungszeit, Bounce-Outs, Haende und Clear-Zyklus."""

    def __init__(
        self,
        settling_ms: int = 300,
        motion_threshold_px: float = 100.0,
        min_dart_area_px: float = 120.0,
        hand_area_threshold_px: float = 18_000.0,
        clear_threshold_px: float = 80.0,
    ) -> None:
        self.settling_ms = settling_ms
        self.motion_threshold_px = motion_threshold_px
        self.min_dart_area_px = min_dart_area_px
        self.hand_area_threshold_px = hand_area_threshold_px
        self.clear_threshold_px = clear_threshold_px
        self._state: CaptureState = CaptureState.IDLE
        self._settling_since_ms: int | None = None
        self._clear_since_ms: int | None = None

    @property
    def state(self) -> CaptureState:
        return self._state

    def force_awaiting_clear(self) -> None:
        """Erzwingt AWAITING_CLEAR (z. B. nach Bust oder Leg-Finish)."""
        self._state = CaptureState.AWAITING_CLEAR
        self._settling_since_ms = None
        self._clear_since_ms = None

    def reset(self) -> None:
        """Setzt die State Machine vollstaendig auf IDLE zurueck."""
        self._state = CaptureState.IDLE
        self._settling_since_ms = None
        self._clear_since_ms = None

    def step(
        self,
        motion_area_px: float,
        new_contour_area_px: float,
        diff_to_empty_px: float,
        timestamp_ms: int,
        dart_count_in_turn: int,
    ) -> StateTransition:
        """Verarbeitet die Messwerte eines einzelnen Frames mit injizierbarer Zeitquelle."""
        previous = self._state

        if self._state == CaptureState.IDLE:
            if motion_area_px >= self.motion_threshold_px:
                self._state = CaptureState.MOTION_DETECTED
                self._settling_since_ms = None
            return StateTransition(
                state=self._state,
                previous_state=previous,
                action="none",
                timestamp_ms=timestamp_ms,
            )

        if self._state == CaptureState.MOTION_DETECTED:
            if motion_area_px < self.motion_threshold_px:
                self._state = CaptureState.SETTLING
                self._settling_since_ms = timestamp_ms
            return StateTransition(
                state=self._state,
                previous_state=previous,
                action="none",
                timestamp_ms=timestamp_ms,
            )

        if self._state == CaptureState.SETTLING:
            if motion_area_px >= self.motion_threshold_px:
                self._state = CaptureState.MOTION_DETECTED
                self._settling_since_ms = None
                return StateTransition(
                    state=self._state,
                    previous_state=previous,
                    action="none",
                    timestamp_ms=timestamp_ms,
                )

            if self._settling_since_ms is None:
                self._settling_since_ms = timestamp_ms

            if timestamp_ms - self._settling_since_ms < self.settling_ms:
                return StateTransition(
                    state=self._state,
                    previous_state=previous,
                    action="none",
                    timestamp_ms=timestamp_ms,
                )

            # Beruhigungszeit erreicht -> SCORING-Entscheidung
            self._state = CaptureState.SCORING
            self._settling_since_ms = None
            return self._evaluate_scoring(
                previous=previous,
                new_contour_area_px=new_contour_area_px,
                timestamp_ms=timestamp_ms,
                dart_count_in_turn=dart_count_in_turn,
            )

        if self._state == CaptureState.SCORING:
            return self._evaluate_scoring(
                previous=previous,
                new_contour_area_px=new_contour_area_px,
                timestamp_ms=timestamp_ms,
                dart_count_in_turn=dart_count_in_turn,
            )

        # AWAITING_CLEAR: warten bis Board wieder leer und stabil ist
        is_board_clear = (
            diff_to_empty_px <= self.clear_threshold_px
            and motion_area_px < self.motion_threshold_px
        )
        if is_board_clear:
            if self._clear_since_ms is None:
                self._clear_since_ms = timestamp_ms
            if timestamp_ms - self._clear_since_ms >= self.settling_ms:
                self._state = CaptureState.IDLE
                self._clear_since_ms = None
                return StateTransition(
                    state=self._state,
                    previous_state=previous,
                    action="board_cleared",
                    timestamp_ms=timestamp_ms,
                )
        else:
            self._clear_since_ms = None

        return StateTransition(
            state=self._state,
            previous_state=previous,
            action="none",
            timestamp_ms=timestamp_ms,
        )

    def _evaluate_scoring(
        self,
        previous: CaptureState,
        new_contour_area_px: float,
        timestamp_ms: int,
        dart_count_in_turn: int,
    ) -> StateTransition:
        if new_contour_area_px >= self.hand_area_threshold_px:
            self._state = CaptureState.AWAITING_CLEAR
            self._clear_since_ms = None
            return StateTransition(
                state=self._state,
                previous_state=previous,
                action="hand_detected",
                timestamp_ms=timestamp_ms,
            )

        if new_contour_area_px < self.min_dart_area_px:
            self._state = CaptureState.IDLE
            return StateTransition(
                state=self._state,
                previous_state=previous,
                action="ignore_bounce_out",
                timestamp_ms=timestamp_ms,
            )

        # Gueltiger Dart: nach Dart 3 (Index >= 2) auf Board-Raeumung warten
        if dart_count_in_turn >= 2:
            self._state = CaptureState.AWAITING_CLEAR
            self._clear_since_ms = None
        else:
            self._state = CaptureState.IDLE

        return StateTransition(
            state=self._state,
            previous_state=previous,
            action="score_dart",
            timestamp_ms=timestamp_ms,
        )
