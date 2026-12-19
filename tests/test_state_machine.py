"""Seam-TDD-Tests fuer backend.capture (State Machine & Dual-Referenz-Manager)."""

from __future__ import annotations

import numpy as np

from backend.capture.reference_manager import DualReferenceManager
from backend.capture.state_machine import CaptureState, CaptureStateMachine


def test_state_machine_full_dart_cycle_and_settling_reset() -> None:
    sm = CaptureStateMachine(
        settling_ms=300,
        motion_threshold_px=100.0,
        min_dart_area_px=120.0,
        hand_area_threshold_px=18000.0,
        clear_threshold_px=80.0,
    )
    assert sm.state == CaptureState.IDLE

    # Ruhe bleibt IDLE
    t0 = sm.step(motion_area_px=20.0, new_contour_area_px=0.0, diff_to_empty_px=10.0, timestamp_ms=0, dart_count_in_turn=0)
    assert t0.state == CaptureState.IDLE
    assert t0.action == "none"

    # Wurf erkannt -> MOTION_DETECTED
    t1 = sm.step(motion_area_px=500.0, new_contour_area_px=0.0, diff_to_empty_px=500.0, timestamp_ms=100, dart_count_in_turn=0)
    assert t1.state == CaptureState.MOTION_DETECTED

    # Bewegung klingt ab -> SETTLING ab t=200
    t2 = sm.step(motion_area_px=10.0, new_contour_area_px=400.0, diff_to_empty_px=400.0, timestamp_ms=200, dart_count_in_turn=0)
    assert t2.state == CaptureState.SETTLING

    # Nach 200 ms erneute Vibration -> Timer-Reset zurueck in MOTION_DETECTED
    t3 = sm.step(motion_area_px=250.0, new_contour_area_px=400.0, diff_to_empty_px=400.0, timestamp_ms=400, dart_count_in_turn=0)
    assert t3.state == CaptureState.MOTION_DETECTED

    # Erneut ruhig ab t=500, nach 250 ms (t=750) noch nicht abgelaufen
    assert sm.step(10.0, 400.0, 400.0, 500, 0).state == CaptureState.SETTLING
    assert sm.step(10.0, 400.0, 400.0, 750, 0).state == CaptureState.SETTLING

    # Nach 300 ms Ruhe (t=800) -> SCORING mit gueltiger Dart-Kontur -> Dart 1 verbuchen, zurueck zu IDLE
    t_score = sm.step(10.0, 400.0, 400.0, 800, dart_count_in_turn=0)
    assert t_score.action == "score_dart"
    assert t_score.state == CaptureState.IDLE


def test_state_machine_bounce_out_ignored() -> None:
    sm = CaptureStateMachine(settling_ms=300, min_dart_area_px=120.0)
    sm.step(500.0, 0.0, 500.0, 0, 0)
    sm.step(5.0, 30.0, 30.0, 100, 0)
    res = sm.step(5.0, 30.0, 30.0, 400, 0)
    assert res.action == "ignore_bounce_out"
    assert res.state == CaptureState.IDLE


def test_state_machine_hand_filter_and_clear_recovery() -> None:
    sm = CaptureStateMachine(
        settling_ms=300,
        hand_area_threshold_px=18000.0,
        clear_threshold_px=80.0,
    )
    sm.step(20000.0, 22000.0, 22000.0, 0, 1)
    sm.step(10.0, 22000.0, 22000.0, 100, 1)
    res_hand = sm.step(10.0, 22000.0, 22000.0, 400, 1)
    assert res_hand.action == "hand_detected"
    assert res_hand.state == CaptureState.AWAITING_CLEAR

    # Board noch nicht leer
    res_still = sm.step(10.0, 0.0, 600.0, 600, 1)
    assert res_still.state == CaptureState.AWAITING_CLEAR
    assert res_still.action == "none"

    # Board leer ab t=1000, nach 200 ms noch AWAITING_CLEAR, nach 300 ms IDLE + board_cleared
    assert sm.step(5.0, 0.0, 20.0, 1000, 1).state == CaptureState.AWAITING_CLEAR
    assert sm.step(5.0, 0.0, 20.0, 1200, 1).state == CaptureState.AWAITING_CLEAR
    res_clear = sm.step(5.0, 0.0, 20.0, 1300, 1)
    assert res_clear.state == CaptureState.IDLE
    assert res_clear.action == "board_cleared"


def test_state_machine_third_dart_transitions_to_awaiting_clear() -> None:
    sm = CaptureStateMachine(settling_ms=300, min_dart_area_px=120.0)
    sm.step(500.0, 400.0, 1200.0, 0, dart_count_in_turn=2)
    sm.step(5.0, 400.0, 1200.0, 100, dart_count_in_turn=2)
    res = sm.step(5.0, 400.0, 1200.0, 400, dart_count_in_turn=2)
    assert res.action == "score_dart"
    assert res.state == CaptureState.AWAITING_CLEAR


def test_dual_reference_manager_isolation_and_drift_reset() -> None:
    mgr = DualReferenceManager()
    empty = np.full((600, 600, 3), 10, dtype=np.uint8)
    dart1 = np.full((600, 600, 3), 40, dtype=np.uint8)
    empty_drifted = np.full((600, 600, 3), 15, dtype=np.uint8)

    mgr.set_empty_ref(empty)
    empty[0, 0] = 255  # Mutation des Aufrufers darf gespeicherte Referenz nicht aendern
    assert mgr.empty_board_ref is not None
    assert mgr.prev_dart_ref is not None
    assert int(mgr.empty_board_ref[0, 0, 0]) == 10
    assert int(mgr.prev_dart_ref[0, 0, 0]) == 10

    mgr.update_prev_dart_ref(dart1)
    assert int(mgr.empty_board_ref[0, 0, 0]) == 10
    assert int(mgr.prev_dart_ref[0, 0, 0]) == 40

    mgr.reset_to_empty(empty_drifted)
    assert int(mgr.empty_board_ref[0, 0, 0]) == 15
    assert int(mgr.prev_dart_ref[0, 0, 0]) == 15
