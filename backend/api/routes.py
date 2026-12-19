"""FastAPI-Routen (Annotated Dependencies, kein Ellipsis, 409/413/422-Schutz)."""

from __future__ import annotations

from typing import Annotated, Literal

import cv2
import numpy as np
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from pydantic import BaseModel, Field

from backend.api.state import AppRuntime
from backend.api.ws import build_ws_message
from backend.models import (
    BoardPoint,
    CalibrationConfig,
    DartScore,
    LegFormat,
    MatchConfig,
    MatchMode,
    ScoreSource,
    SessionArchive,
)
from backend.scoring.engine import ScoringEngine
from backend.storage import RevisionConflictError

router = APIRouter()


def get_runtime(request: Request) -> AppRuntime:
    runtime = getattr(request.app.state, "runtime", None)
    if not isinstance(runtime, AppRuntime):
        raise RuntimeError("AppRuntime ist nicht initialisiert.")
    return runtime


RuntimeDep = Annotated[AppRuntime, Depends(get_runtime)]


class CalibrationUpsertRequest(BaseModel):
    if_revision: int = Field(ge=0)
    source_points: list[BoardPoint] = Field(min_length=4, max_length=4)


class MatchCreateRequest(BaseModel):
    if_revision: int = Field(ge=0)
    mode: MatchMode = Field(default=501)
    leg_format: LegFormat = Field(default="first_to")
    legs_target: int = Field(default=3, ge=1)
    players: list[str] = Field(min_length=1, max_length=4)


class DartInputRequest(BaseModel):
    if_revision: int = Field(ge=0)
    segment: int = Field(ge=0, le=25)
    multiplier: Literal[0, 1, 2, 3]
    source: ScoreSource = Field(default="manual")


class RevisionOnlyRequest(BaseModel):
    if_revision: int = Field(ge=0)


def _score_from_input(
    segment: int,
    multiplier: Literal[0, 1, 2, 3],
    source: ScoreSource,
) -> DartScore:
    if multiplier == 0 or segment == 0:
        return DartScore(segment=0, multiplier=0, points=0, label="Miss", source=source)
    if segment == 25:
        label = "Bull" if multiplier == 2 else "25"
        return DartScore(
            segment=25,
            multiplier=multiplier,
            points=25 * multiplier,
            label=label,
            source=source,
        )
    prefix = {1: "S", 2: "D", 3: "T"}[multiplier]
    return DartScore(
        segment=segment,
        multiplier=multiplier,
        points=segment * multiplier,
        label=f"{prefix}{segment}",
        source=source,
    )


def _save_session_or_409(runtime: AppRuntime, if_revision: int) -> dict[str, object]:
    archive = SessionArchive(
        config=runtime.scoring_engine.config,
        events=list(runtime.scoring_engine.get_state().events),
    )
    try:
        envelope = runtime.session_store.save(archive, if_revision=if_revision)
    except RevisionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "expected_revision": exc.expected_revision,
                "provided_revision": exc.provided_revision,
            },
        ) from exc

    runtime.session_revision = envelope.meta.revision
    return {
        "meta": envelope.meta.model_dump(mode="json"),
        "state": runtime.scoring_engine.get_state().model_dump(mode="json"),
    }


@router.get("/api/health")
async def health(runtime: RuntimeDep) -> dict[str, object]:
    return runtime.health_payload()


@router.get("/api/calibration")
async def get_calibration(runtime: RuntimeDep) -> dict[str, object]:
    envelope = runtime.calibration_store.load()
    if envelope is None:
        return {"meta": {"revision": 0, "updated_at_utc": None}, "data": None}
    return envelope.model_dump(mode="json")


@router.put("/api/calibration")
async def put_calibration(
    payload: CalibrationUpsertRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    try:
        matrix = runtime.calibration_engine.compute_homography(payload.source_points)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    cfg = CalibrationConfig(source_points=payload.source_points)
    try:
        envelope = runtime.calibration_store.save(cfg, if_revision=payload.if_revision)
    except RevisionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "expected_revision": exc.expected_revision,
                "provided_revision": exc.provided_revision,
            },
        ) from exc

    runtime.pipeline.set_homography(matrix)
    runtime.calibrated = True
    await runtime.ws_manager.broadcast("state", runtime.health_payload())
    return envelope.model_dump(mode="json")


@router.post("/api/match", status_code=status.HTTP_201_CREATED)
async def create_match(
    payload: MatchCreateRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    try:
        cfg = MatchConfig(
            mode=payload.mode,
            leg_format=payload.leg_format,
            legs_target=payload.legs_target,
            players=payload.players,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    previous_engine = runtime.scoring_engine
    runtime.scoring_engine = ScoringEngine(config=cfg)
    try:
        result = _save_session_or_409(runtime, if_revision=payload.if_revision)
    except HTTPException:
        runtime.scoring_engine = previous_engine
        raise

    await runtime.ws_manager.broadcast("match", result)
    return result


@router.get("/api/match")
async def get_match(runtime: RuntimeDep) -> dict[str, object]:
    envelope = runtime.session_store.load()
    meta = (
        envelope.meta.model_dump(mode="json")
        if envelope is not None
        else {"revision": runtime.session_revision, "updated_at_utc": None}
    )
    return {
        "meta": meta,
        "state": runtime.scoring_engine.get_state().model_dump(mode="json"),
    }


@router.post("/api/match/dart")
async def post_match_dart(
    payload: DartInputRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    current_rev = runtime.session_revision
    if payload.if_revision != current_rev:
        msg = f"Revisionskonflikt: erwartet {current_rev}, erhalten {payload.if_revision}."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": msg,
                "expected_revision": current_rev,
                "provided_revision": payload.if_revision,
            },
        )

    try:
        score = _score_from_input(payload.segment, payload.multiplier, payload.source)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    previous_events = list(runtime.scoring_engine.get_state().events)
    try:
        runtime.scoring_engine.record_dart(score)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    try:
        result = _save_session_or_409(runtime, if_revision=payload.if_revision)
    except HTTPException:
        runtime.scoring_engine = ScoringEngine(
            config=runtime.scoring_engine.config,
            events=previous_events,
        )
        raise

    await runtime.ws_manager.broadcast("match", result)
    return result


@router.patch("/api/match/dart/{event_id}")
async def patch_match_dart(
    event_id: str,
    payload: DartInputRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    current_rev = runtime.session_revision
    if payload.if_revision != current_rev:
        msg = f"Revisionskonflikt: erwartet {current_rev}, erhalten {payload.if_revision}."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": msg,
                "expected_revision": current_rev,
                "provided_revision": payload.if_revision,
            },
        )

    try:
        score = _score_from_input(payload.segment, payload.multiplier, payload.source)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    previous_events = list(runtime.scoring_engine.get_state().events)
    try:
        runtime.scoring_engine.patch_dart(event_id=event_id, new_score=score)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    try:
        result = _save_session_or_409(runtime, if_revision=payload.if_revision)
    except HTTPException:
        runtime.scoring_engine = ScoringEngine(
            config=runtime.scoring_engine.config,
            events=previous_events,
        )
        raise

    await runtime.ws_manager.broadcast("match", result)
    return result


@router.post("/api/match/undo")
async def undo_match_dart(
    payload: RevisionOnlyRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    previous_events = list(runtime.scoring_engine.get_state().events)
    runtime.scoring_engine.undo_last_dart()
    try:
        result = _save_session_or_409(runtime, if_revision=payload.if_revision)
    except HTTPException:
        runtime.scoring_engine = ScoringEngine(
            config=runtime.scoring_engine.config,
            events=previous_events,
        )
        raise

    await runtime.ws_manager.broadcast("match", result)
    return result


@router.post("/api/match/next-turn")
async def next_match_turn(
    payload: RevisionOnlyRequest,
    runtime: RuntimeDep,
) -> dict[str, object]:
    previous_events = list(runtime.scoring_engine.get_state().events)
    runtime.scoring_engine.next_turn()
    try:
        result = _save_session_or_409(runtime, if_revision=payload.if_revision)
    except HTTPException:
        runtime.scoring_engine = ScoringEngine(
            config=runtime.scoring_engine.config,
            events=previous_events,
        )
        raise

    await runtime.ws_manager.broadcast("match", result)
    return result


@router.post("/api/capture/frame")
async def upload_capture_frame(
    request: Request,
    runtime: RuntimeDep,
) -> dict[str, object]:
    raw_bytes = await request.body()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leerer Frame-Payload.",
        )

    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if decoded is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bild konnte nicht als JPEG/PNG dekodiert werden.",
        )

    frame = np.asarray(decoded, dtype=np.uint8)
    dart_count = len(runtime.scoring_engine.get_state().current_turn_darts)
    state_name, scored_hits = runtime.pipeline.process_frame(frame, dart_count_in_turn=dart_count)

    recorded_payload: list[dict[str, dict[str, object]]] = []
    for hit, score in scored_hits:
        state_before = runtime.scoring_engine.get_state()
        if state_before.winner_index is None:
            new_state = runtime.scoring_engine.record_dart(score=score, hit=hit)
            if new_state.last_event_status in ("bust", "leg_won", "match_won"):
                runtime.pipeline.state_machine.force_awaiting_clear()
                state_name = runtime.pipeline.state_machine.state.value
            saved = _save_session_or_409(runtime, if_revision=runtime.session_revision)
            await runtime.ws_manager.broadcast("match", saved)
        hit_data = {
            "hit": hit.model_dump(mode="json"),
            "score": score.model_dump(mode="json"),
        }
        recorded_payload.append(hit_data)
        await runtime.ws_manager.broadcast("hit", hit_data)

    await runtime.ws_manager.broadcast("state", runtime.health_payload())
    return {
        "capture_state": state_name,
        "hits": recorded_payload,
    }


@router.post("/api/capture/recalibrate-ref")
async def recalibrate_empty_ref(runtime: RuntimeDep) -> dict[str, object]:
    updated = runtime.pipeline.recalibrate_empty_ref()
    await runtime.ws_manager.broadcast("state", runtime.health_payload())
    return {
        "status": "ok",
        "updated": updated,
        "capture_state": runtime.pipeline.state_machine.state.value,
    }


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    runtime = getattr(websocket.app.state, "runtime", None)
    if not isinstance(runtime, AppRuntime):
        await websocket.close(code=1011)
        return

    await runtime.ws_manager.connect(websocket)
    try:
        await websocket.send_json(build_ws_message("state", runtime.health_payload()))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        runtime.ws_manager.disconnect(websocket)
    except Exception:
        runtime.ws_manager.disconnect(websocket)
