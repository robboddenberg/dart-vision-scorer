"""Seam-TDD-Tests fuer backend.scoring (501/301 Double-Out, Legs, Undo & Checkouts)."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from backend.models import DartScore, MatchConfig
from backend.scoring.checkouts import CheckoutGuide
from backend.scoring.engine import ScoringEngine


def _dart(
    segment: int,
    multiplier: Literal[0, 1, 2, 3],
    label: str | None = None,
) -> DartScore:
    points = 0 if multiplier == 0 else segment * multiplier
    if label is None:
        if multiplier == 0:
            label = "Miss"
        elif segment == 25 and multiplier == 2:
            label = "Bull"
        elif segment == 25 and multiplier == 1:
            label = "25"
        else:
            prefix = {1: "S", 2: "D", 3: "T"}[multiplier]
            label = f"{prefix}{segment}"
    return DartScore(
        segment=segment,
        multiplier=multiplier,
        points=points,
        label=label,
        source="manual",
    )


def _label_points(label: str) -> tuple[int, bool]:
    if label == "Bull":
        return 50, True
    if label == "25":
        return 25, False
    prefix = label[0]
    val = int(label[1:])
    if prefix == "D":
        return val * 2, True
    if prefix == "T":
        return val * 3, False
    if prefix == "S":
        return val, False
    raise AssertionError(f"Unbekanntes Checkout-Label: {label}")


def test_checkout_guide_bogeys_and_dart_sensitivity() -> None:
    guide = CheckoutGuide()

    assert guide.suggest(170, 3) == ["T20", "T20", "Bull"]
    assert guide.suggest(170, 2) is None
    assert guide.suggest(170, 1) is None

    for bogey in (169, 168, 166, 165, 163, 162, 159):
        assert guide.suggest(bogey, 3) is None

    assert guide.suggest(110, 2) == ["T20", "Bull"]
    assert guide.suggest(100, 2) == ["T20", "D20"]
    for impossible_2 in (111, 109, 108, 106, 105, 103, 102, 99):
        assert guide.suggest(impossible_2, 2) is None

    assert guide.suggest(50, 1) == ["Bull"]
    assert guide.suggest(40, 1) == ["D20"]
    assert guide.suggest(2, 1) == ["D1"]
    for impossible_1 in (1, 3, 39, 41, 42, 48, 52):
        assert guide.suggest(impossible_1, 1) is None

    # Mathematische Konsistenz ueber den kompletten Bereich 2..170 fuer 1/2/3 Darts
    for rem in range(2, 171):
        for darts_left in (1, 2, 3):
            path = guide.suggest(rem, darts_left)
            if path is None:
                continue
            assert 1 <= len(path) <= darts_left
            total = 0
            last_is_double = False
            for step in path:
                pts, is_double = _label_points(step)
                total += pts
                last_is_double = is_double
            assert total == rem
            assert last_is_double is True


def test_match_config_validates_best_of_odd_and_modes() -> None:
    cfg = MatchConfig(mode=301, leg_format="best_of", legs_target=5, players=["Robin", "Max"])
    engine = ScoringEngine(cfg)
    state = engine.get_state()
    assert state.legs_to_win == 3
    assert state.players[0].remaining == 301

    with pytest.raises(ValidationError):
        MatchConfig(mode=501, leg_format="best_of", legs_target=4, players=["Robin"])

    with pytest.raises(ValidationError):
        MatchConfig.model_validate(
            {"mode": 401, "leg_format": "first_to", "legs_target": 1, "players": ["Robin"]}
        )


def test_double_out_bust_cases_and_immediate_turn_end() -> None:
    cfg = MatchConfig(mode=301, leg_format="first_to", legs_target=2, players=["A", "B"])
    engine = ScoringEngine(cfg)

    # Spieler A auf 40 herunterspielen: 180 + 81 (T19 + S24 geht nicht -> T19=57 + S20=20 + S4=4)
    for d in (_dart(20, 3), _dart(20, 3), _dart(20, 3)):
        engine.record_dart(d)
    # Spieler B wirft 3x Miss
    for _ in range(3):
        engine.record_dart(_dart(0, 0))
    # Spieler A wirft T19 (57), S20 (20), S4 (4) -> Rest 40
    for d in (_dart(19, 3), _dart(20, 1), _dart(4, 1)):
        engine.record_dart(d)
    # Spieler B 3x Miss
    for _ in range(3):
        engine.record_dart(_dart(0, 0))

    assert engine.get_state().players[0].remaining == 40
    assert engine.get_state().checkout_suggestion == ["D20"]

    # Bust 1: Dart 1 S20 -> 20, Dart 2 T20 (-40 < 0) -> sofortiger Bust, Rueckfall auf 40, B ist dran
    engine.record_dart(_dart(20, 1))
    assert engine.get_state().players[0].remaining == 20
    state_bust = engine.record_dart(_dart(20, 3))
    assert state_bust.last_event_status == "bust"
    assert state_bust.players[0].remaining == 40
    assert state_bust.current_player_index == 1

    # Spieler B 3x Miss
    for _ in range(3):
        engine.record_dart(_dart(0, 0))

    # Bust 2: Rest == 1 (von 40 erst S19 -> 21, dann S20 -> 1 -> Bust!)
    engine.record_dart(_dart(19, 1))
    state_one = engine.record_dart(_dart(20, 1))
    assert state_one.last_event_status == "bust"
    assert state_one.players[0].remaining == 40
    assert state_one.current_player_index == 1

    # Spieler B 3x Miss
    for _ in range(3):
        engine.record_dart(_dart(0, 0))

    # Bust 3: Rest == 0 ohne Double (S20 + S20 = 40, aber kein Double -> Bust!)
    engine.record_dart(_dart(20, 1))
    state_no_double = engine.record_dart(_dart(20, 1))
    assert state_no_double.last_event_status == "bust"
    assert state_no_double.players[0].remaining == 40
    assert state_no_double.current_player_index == 1


def test_leg_win_bullseye_alternating_throw_and_undo_across_leg() -> None:
    cfg = MatchConfig(mode=301, leg_format="first_to", legs_target=2, players=["A", "B", "C"])
    engine = ScoringEngine(cfg)

    # A: 180 -> 121
    for _ in range(3):
        engine.record_dart(_dart(20, 3))
    # B und C: je 3x Miss
    for _ in range(6):
        engine.record_dart(_dart(0, 0))

    # A checkt 121 per T20 (60) + S11 (11) + Bull (50)
    engine.record_dart(_dart(20, 3))
    engine.record_dart(_dart(11, 1))
    state_leg = engine.record_dart(_dart(25, 2))
    assert state_leg.last_event_status == "leg_won"
    assert state_leg.players[0].legs_won == 1
    assert state_leg.current_leg_index == 1
    # Wechselnder Anwurf: Leg 1 startet mit Spieler 1 (B)
    assert state_leg.current_player_index == 1
    assert all(p.remaining == 301 for p in state_leg.players)
    # 3-Dart-Average fuer A: 301 Punkte in 6 Darts -> 150.5
    assert state_leg.players[0].three_dart_average == pytest.approx(150.5, abs=0.01)

    # Undo ueber Leg-Grenze hinweg stellt Leg 0 mit Rest 50 fuer A wieder her
    state_undo = engine.undo_last_dart()
    assert state_undo.current_leg_index == 0
    assert state_undo.current_player_index == 0
    assert state_undo.players[0].legs_won == 0
    assert state_undo.players[0].remaining == 50
    assert state_undo.checkout_suggestion == ["Bull"]


def test_patch_dart_replay_and_next_turn_padding() -> None:
    cfg = MatchConfig(mode=501, leg_format="first_to", legs_target=1, players=["A", "B"])
    engine = ScoringEngine(cfg)

    s1 = engine.record_dart(_dart(20, 3))  # 60 -> 441
    first_event_id = s1.events[0].event_id
    # Fruehes next_turn fuellt Dart 2 und Dart 3 als Miss auf und wechselt zu B
    s_next = engine.next_turn()
    assert s_next.current_player_index == 1
    assert s_next.players[0].remaining == 441
    assert s_next.players[0].darts_thrown == 3
    assert s_next.players[0].three_dart_average == pytest.approx(60.0, abs=0.01)

    # Ein-Klick-Korrektur von T20 -> S20 replayed sauber auf 481 und Average 20.0
    s_patched = engine.patch_dart(first_event_id, _dart(20, 1))
    assert s_patched.players[0].remaining == 481
    assert s_patched.players[0].three_dart_average == pytest.approx(20.0, abs=0.01)
