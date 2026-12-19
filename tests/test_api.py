"""Seam-TDD-Tests fuer backend.api (REST-Endpunkte, 409/413-Schutz, WebSocket & Frontend)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.calibration.homography import CalibrationEngine
from backend.config import AppSettings


def _make_client(tmp_path: Path, max_upload_bytes: int = 5_242_880) -> TestClient:
    settings = AppSettings(
        data_dir=tmp_path / "data",
        max_upload_bytes=max_upload_bytes,
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_health_and_static_frontend(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "capture_state" in body
    assert body["calibrated"] is False

    html_res = client.get("/")
    assert html_res.status_code == 200
    assert "dart-vision-scorer" in html_res.text


def test_calibration_roundtrip_and_409_conflict(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    targets = CalibrationEngine().canonical_target_points()
    payload = {
        "if_revision": 0,
        "source_points": [{"x": p.x + 10.0, "y": p.y + 5.0} for p in targets],
    }

    put_res = client.put("/api/calibration", json=payload)
    assert put_res.status_code == 200
    assert put_res.json()["meta"]["revision"] == 1

    get_res = client.get("/api/calibration")
    assert get_res.status_code == 200
    assert get_res.json()["meta"]["revision"] == 1

    # Veraltete Revision 0 -> 409 Conflict
    conflict_res = client.put("/api/calibration", json=payload)
    assert conflict_res.status_code == 409

    # Kollineare Punkte -> 422 Unprocessable Entity
    bad_payload = {
        "if_revision": 1,
        "source_points": [
            {"x": 10.0, "y": 10.0},
            {"x": 20.0, "y": 20.0},
            {"x": 30.0, "y": 30.0},
            {"x": 40.0, "y": 40.0},
        ],
    }
    collinear_res = client.put("/api/calibration", json=bad_payload)
    assert collinear_res.status_code == 422


def test_match_lifecycle_patch_undo_next_turn_and_409(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    create_res = client.post(
        "/api/match",
        json={
            "if_revision": 0,
            "mode": 301,
            "leg_format": "first_to",
            "legs_target": 2,
            "players": ["Robin", "Max"],
        },
    )
    assert create_res.status_code == 201
    rev = create_res.json()["meta"]["revision"]
    assert rev == 1

    # Veraltete Revision bei POST /api/match -> 409 Conflict
    conflict_match = client.post(
        "/api/match",
        json={
            "if_revision": 0,
            "mode": 501,
            "leg_format": "first_to",
            "legs_target": 1,
            "players": ["Robin"],
        },
    )
    assert conflict_match.status_code == 409

    # Dart 1: T20 (60 -> Rest 241)
    d1 = client.post(
        "/api/match/dart",
        json={"if_revision": rev, "segment": 20, "multiplier": 3, "source": "manual"},
    )
    assert d1.status_code == 200
    rev = d1.json()["meta"]["revision"]
    state1 = d1.json()["state"]
    assert state1["players"][0]["remaining"] == 241
    event_id = state1["events"][0]["event_id"]

    # Ein-Klick-Korrektur: T20 -> S20 (20 -> Rest 281)
    patched = client.patch(
        f"/api/match/dart/{event_id}",
        json={"if_revision": rev, "segment": 20, "multiplier": 1, "source": "override"},
    )
    assert patched.status_code == 200
    rev = patched.json()["meta"]["revision"]
    assert patched.json()["state"]["players"][0]["remaining"] == 281

    # next-turn wechselt zu Spieler 1 (Max)
    nt = client.post("/api/match/next-turn", json={"if_revision": rev})
    assert nt.status_code == 200
    rev = nt.json()["meta"]["revision"]
    assert nt.json()["state"]["current_player_index"] == 1

    # Undo rollt die aufgefuellten Misses zurueck
    undo = client.post("/api/match/undo", json={"if_revision": rev})
    assert undo.status_code == 200
    assert undo.json()["state"]["current_player_index"] == 0


def test_frame_upload_max_body_size_413_and_recalibrate_ref(tmp_path: Path) -> None:
    client = _make_client(tmp_path, max_upload_bytes=2048)

    # Kleines gueltiges PNG unter 2048 Bytes -> 200 OK
    small_img = np.zeros((32, 32, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", small_img)
    assert ok
    small_bytes = encoded.tobytes()
    assert len(small_bytes) < 2048

    res_ok = client.post(
        "/api/capture/frame",
        content=small_bytes,
        headers={"Content-Type": "image/png"},
    )
    assert res_ok.status_code == 200
    assert "capture_state" in res_ok.json()

    # Zu grosser Body (> 2048 Bytes) -> 413 Payload Too Large
    oversized = b"x" * 3000
    res_413 = client.post(
        "/api/capture/frame",
        content=oversized,
        headers={"Content-Type": "image/png"},
    )
    assert res_413.status_code == 413

    recal_res = client.post("/api/capture/recalibrate-ref")
    assert recal_res.status_code == 200
    assert recal_res.json()["status"] == "ok"


def test_websocket_live_emits_initial_state(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    with client.websocket_connect("/ws/live") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "state"
        assert "timestamp_utc" in msg
        assert "payload" in msg
        assert "capture_state" in msg["payload"]
