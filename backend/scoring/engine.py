"""Deterministische 501/301 Double-Out-Turnier-Engine mit Event-Replay und Undo."""

from __future__ import annotations

import datetime
import uuid
from typing import Literal

from backend.models import (
    DartEvent,
    DartScore,
    EventStatus,
    MatchConfig,
    MatchState,
    NormalizedHit,
    PlayerState,
)
from backend.scoring.checkouts import CheckoutGuide


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


class ScoringEngine:
    """Verwaltet Turnierregeln 501/301 Double-Out per deterministischem Event-Replay."""

    def __init__(
        self,
        config: MatchConfig,
        events: list[DartEvent] | None = None,
        checkout_guide: CheckoutGuide | None = None,
    ) -> None:
        self.config = config
        self._events: list[DartEvent] = list(events) if events is not None else []
        self._checkout_guide = checkout_guide if checkout_guide is not None else CheckoutGuide()

    @property
    def legs_to_win(self) -> int:
        if self.config.leg_format == "first_to":
            return self.config.legs_target
        return self.config.legs_target // 2 + 1

    def get_state(self) -> MatchState:
        """Berechnet den aktuellen Match-Zustand deterministisch aus dem Event-Log."""
        return self._replay(self._events)

    def record_dart(
        self,
        score: DartScore,
        hit: NormalizedHit | None = None,
        event_id: str | None = None,
        timestamp_utc: str | None = None,
    ) -> MatchState:
        """Verbucht einen einzelnen Dart und liefert den neuen Match-Zustand."""
        current = self.get_state()
        if current.winner_index is not None:
            raise ValueError("Match ist bereits beendet.")

        thrown_count = len(current.current_turn_darts)
        dart_in_turn: Literal[1, 2, 3]
        if thrown_count == 0:
            dart_in_turn = 1
        elif thrown_count == 1:
            dart_in_turn = 2
        elif thrown_count == 2:
            dart_in_turn = 3
        else:
            raise ValueError("Ungueltiger Dart-Slot innerhalb der Aufnahme.")

        turn_index = sum(1 for ev in self._events if ev.leg_index == current.current_leg_index) // 3
        event = DartEvent(
            event_id=event_id if event_id is not None else uuid.uuid4().hex,
            player_index=current.current_player_index,
            leg_index=current.current_leg_index,
            turn_index=turn_index,
            dart_in_turn=dart_in_turn,
            score=score,
            hit=hit,
            timestamp_utc=timestamp_utc if timestamp_utc is not None else _utc_now_iso(),
        )
        self._events.append(event)
        return self.get_state()

    def patch_dart(self, event_id: str, new_score: DartScore) -> MatchState:
        """Ersetzt den Score eines Events im Verlauf und replayed das Match deterministisch."""
        updated = False
        rebuilt: list[DartEvent] = []
        for ev in self._events:
            if ev.event_id == event_id:
                rebuilt.append(ev.model_copy(update={"score": new_score}))
                updated = True
            else:
                rebuilt.append(ev)

        if not updated:
            raise KeyError(f"Unbekannte event_id: {event_id}")

        self._events = rebuilt
        return self.get_state()

    def undo_last_dart(self) -> MatchState:
        """Macht das letzte DartEvent ueber Zug-, Leg- und Match-Grenzen hinweg rueckgaengig."""
        if not self._events:
            return self.get_state()
        self._events.pop()
        return self.get_state()

    def next_turn(self) -> MatchState:
        """Beendet eine angefangene Aufnahme fruehzeitig durch Auffuellen offener Darts als Miss."""
        current = self.get_state()
        if current.winner_index is not None:
            return current

        thrown = len(current.current_turn_darts)
        missing = 3 - thrown
        for _ in range(missing):
            self.record_dart(
                DartScore(segment=0, multiplier=0, points=0, label="Miss", source="manual")
            )
        return self.get_state()

    def _replay(self, events: list[DartEvent]) -> MatchState:
        num_players = len(self.config.players)
        remaining = [int(self.config.mode)] * num_players
        legs_won = [0] * num_players
        completed_darts = [0] * num_players
        completed_points = [0] * num_players

        current_leg_index = 0
        current_player_index = 0
        visit_start_remaining = remaining[current_player_index]
        current_turn_darts: list[DartEvent] = []
        winner_index: int | None = None
        last_event_status: EventStatus = "ok"

        for ev in events:
            if winner_index is not None:
                break

            p = current_player_index
            new_rem = remaining[p] - ev.score.points
            is_double_finish = ev.score.multiplier == 2

            if new_rem < 0 or new_rem == 1 or (new_rem == 0 and not is_double_finish):
                # Bust: Aufnahme sofort beenden, Score zuruecksetzen, 3 Darts zaehlen
                remaining[p] = visit_start_remaining
                completed_darts[p] += 3
                current_turn_darts = []
                current_player_index = (p + 1) % num_players
                visit_start_remaining = remaining[current_player_index]
                last_event_status = "bust"
                continue

            if new_rem == 0 and is_double_finish:
                # Gueltiger Double-/Bullseye-Checkout
                darts_used = len(current_turn_darts) + 1
                completed_points[p] += visit_start_remaining
                completed_darts[p] += darts_used
                remaining[p] = 0
                legs_won[p] += 1
                current_turn_darts = []

                if legs_won[p] >= self.legs_to_win:
                    winner_index = p
                    last_event_status = "match_won"
                else:
                    current_leg_index += 1
                    remaining = [int(self.config.mode)] * num_players
                    current_player_index = current_leg_index % num_players
                    visit_start_remaining = remaining[current_player_index]
                    last_event_status = "leg_won"
                continue

            # Gueltiger regulaerer Dart
            remaining[p] = new_rem
            current_turn_darts.append(ev)
            last_event_status = "ok"

            if len(current_turn_darts) == 3:
                completed_points[p] += visit_start_remaining - remaining[p]
                completed_darts[p] += 3
                current_turn_darts = []
                current_player_index = (p + 1) % num_players
                visit_start_remaining = remaining[current_player_index]

        players: list[PlayerState] = []
        for idx, name in enumerate(self.config.players):
            darts = completed_darts[idx]
            points = completed_points[idx]
            if winner_index is None and idx == current_player_index and current_turn_darts:
                darts += len(current_turn_darts)
                points += visit_start_remaining - remaining[idx]
            avg = round((points / darts) * 3.0, 2) if darts > 0 else 0.0
            players.append(
                PlayerState(
                    name=name,
                    remaining=remaining[idx],
                    legs_won=legs_won[idx],
                    darts_thrown=darts,
                    points_scored=points,
                    three_dart_average=avg,
                )
            )

        checkout_suggestion: list[str] | None = None
        if winner_index is None:
            darts_left = 3 - len(current_turn_darts)
            checkout_suggestion = self._checkout_guide.suggest(
                remaining[current_player_index],
                darts_left,
            )

        return MatchState(
            config=self.config,
            legs_to_win=self.legs_to_win,
            current_leg_index=current_leg_index,
            current_player_index=current_player_index,
            current_turn_darts=list(current_turn_darts),
            players=players,
            checkout_suggestion=checkout_suggestion,
            winner_index=winner_index,
            last_event_status=last_event_status,
            events=list(events),
        )
