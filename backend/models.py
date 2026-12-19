"""Typisierte Pydantic-v2-Vertraege fuer alle Module (ohne Ellipsis-Defaults)."""

from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator

ScoreSource = Literal["vision", "manual", "override"]
MatchMode = Literal[301, 501]
LegFormat = Literal["first_to", "best_of"]
EventStatus = Literal["ok", "bust", "leg_won", "match_won"]

T = TypeVar("T", bound=BaseModel)


class BoardPoint(BaseModel):
    """Ein 2D-Punkt in Bild- oder Board-Koordinaten."""

    x: float
    y: float


class RawFrame(BaseModel):
    """Metadaten eines rohen Kamera-Frames."""

    frame_id: int = Field(ge=0)
    timestamp_ms: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    source: str = Field(default="camera", min_length=1)


class NormalizedHit(BaseModel):
    """Erkannter Treffer auf dem normierten 600x600-Board."""

    r: float = Field(ge=0.0)
    theta: float = Field(ge=0.0, lt=360.0)
    x: float
    y: float
    confidence: float = Field(ge=0.0, le=1.0)


class DartScore(BaseModel):
    """Deterministisch bewerteter einzelner Dart-Treffer."""

    segment: int = Field(ge=0, le=25)
    multiplier: Literal[0, 1, 2, 3]
    points: int = Field(ge=0, le=60)
    label: str = Field(min_length=1)
    source: ScoreSource = Field(default="vision")

    @model_validator(mode="after")
    def validate_score_consistency(self) -> DartScore:
        if self.multiplier == 0:
            if self.segment != 0 or self.points != 0:
                raise ValueError("Miss erfordert segment=0, multiplier=0 und points=0.")
            return self

        if self.segment == 25:
            if self.multiplier not in (1, 2):
                raise ValueError("Bull erlaubt nur multiplier 1 (25) oder 2 (50).")
        elif not (1 <= self.segment <= 20):
            raise ValueError("Gueltige Segmente sind 1..20, 25 (Bull) oder 0 (Miss).")

        expected = self.segment * self.multiplier
        if self.points != expected:
            raise ValueError(
                f"Punkte {self.points} passen nicht zu {self.segment} x {self.multiplier}."
            )
        return self


class DartEvent(BaseModel):
    """Chronologisches Einzelwurf-Event fuer Replay, Undo und Korrektur."""

    event_id: str = Field(min_length=1)
    player_index: int = Field(ge=0, le=3)
    leg_index: int = Field(ge=0)
    turn_index: int = Field(ge=0)
    dart_in_turn: Literal[1, 2, 3]
    score: DartScore
    hit: NormalizedHit | None = Field(default=None)
    timestamp_utc: str = Field(min_length=1)


class CalibrationConfig(BaseModel):
    """Persistierbare 4-Punkt-Kalibrierung auf den aeusseren Double-Ring."""

    source_points: list[BoardPoint] = Field(min_length=4, max_length=4)
    board_size: int = Field(default=600, gt=0)
    r_outer_px: float = Field(default=250.0, gt=0.0)
    roi_radius_px: int = Field(default=265, gt=0)


class MatchConfig(BaseModel):
    """Turnier-Setup im MVP-Scope (ausschliesslich 501/301 Double-Out)."""

    mode: MatchMode = Field(default=501)
    leg_format: LegFormat = Field(default="first_to")
    legs_target: int = Field(default=3, ge=1)
    players: list[str] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def validate_match_rules(self) -> MatchConfig:
        cleaned = [name.strip() for name in self.players]
        if any(not name for name in cleaned):
            raise ValueError("Spielernamen duerfen nicht leer sein.")
        self.players = cleaned

        if self.leg_format == "best_of" and self.legs_target % 2 == 0:
            raise ValueError("Best-of erfordert eine ungerade Leg-Anzahl (z. B. 1, 3, 5).")
        return self


class PlayerState(BaseModel):
    """Berechneter Spielstand eines einzelnen Spielers."""

    name: str
    remaining: int = Field(ge=0)
    legs_won: int = Field(ge=0)
    darts_thrown: int = Field(ge=0)
    points_scored: int = Field(ge=0)
    three_dart_average: float = Field(ge=0.0)


class CheckoutSuggestion(BaseModel):
    """Deterministischer Checkout-Vorschlag fuer die verbleibenden Darts."""

    remaining: int = Field(ge=0)
    darts_left: Literal[1, 2, 3]
    path: list[str] | None = Field(default=None)


class MatchState(BaseModel):
    """Vollstaendiger aktueller Match-Zustand nach Event-Replay."""

    config: MatchConfig
    legs_to_win: int = Field(ge=1)
    current_leg_index: int = Field(ge=0)
    current_player_index: int = Field(ge=0, le=3)
    current_turn_darts: list[DartEvent]
    players: list[PlayerState]
    checkout_suggestion: list[str] | None = Field(default=None)
    winner_index: int | None = Field(default=None)
    last_event_status: EventStatus = Field(default="ok")
    events: list[DartEvent]


class StorageMeta(BaseModel):
    """Revisions-Metadaten fuer optimistisches Locking (HTTP 409)."""

    revision: int = Field(default=0, ge=0)
    updated_at_utc: str = Field(min_length=1)


class StorageEnvelope(BaseModel, Generic[T]):
    """Atomarer Persistenz-Container mit Revisionsschutz."""

    meta: StorageMeta
    data: T


class SessionArchive(BaseModel):
    """Persistierbarer Zustand der aktiven Session."""

    config: MatchConfig
    events: list[DartEvent] = Field(default_factory=list)
