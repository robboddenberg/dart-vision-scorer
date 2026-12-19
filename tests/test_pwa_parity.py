"""Seam-TDD-Tests fuer Phase 4 (Dual-Mode Standalone Mobile Vision PWA & GitHub Pages)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.config import AppSettings

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def test_frontend_checkouts_byte_identical_to_backend() -> None:
    backend_checkouts = ROOT / "backend" / "scoring" / "checkouts.json"
    frontend_checkouts = FRONTEND / "checkouts.json"
    assert frontend_checkouts.is_file()
    assert frontend_checkouts.read_bytes() == backend_checkouts.read_bytes()


def test_pwa_manifest_and_service_worker_valid() -> None:
    manifest_path = FRONTEND / "manifest.json"
    sw_path = FRONTEND / "sw.js"
    assert manifest_path.is_file()
    assert sw_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "./"
    assert manifest["theme_color"].lower() == "#0b0d11"
    assert manifest["background_color"].lower() == "#0b0d11"
    icons = manifest.get("icons", [])
    assert any(icon.get("src") == "./icon.svg" for icon in icons)

    sw_text = sw_path.read_text(encoding="utf-8")
    for required_asset in (
        "./index.html",
        "./style.css",
        "./app.js",
        "./vision-engine.js",
        "./scoring-engine.js",
        "./checkouts.json",
        "./icon.svg",
    ):
        assert required_asset in sw_text

    # Service Worker muss /api/-Requests strikt vom Caching ausnehmen
    assert "/api/" in sw_text


def test_index_html_uses_relative_paths_and_ios_camera_video() -> None:
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")

    # Keine /static/...-Pfade, die auf GitHub Pages /dart-vision-scorer/ brechen
    assert "/static/" not in html
    assert 'href="./style.css"' in html
    assert 'href="./manifest.json"' in html
    assert 'href="./icon.svg"' in html
    assert 'src="./scoring-engine.js"' in html
    assert 'src="./vision-engine.js"' in html
    assert 'src="./app.js"' in html

    # iOS-Safari-konformes Kamera-Video-Element fuer Rueckkamera auf dem Dreifuss
    video_match = re.search(r"<video\b[^>]*>", html)
    assert video_match is not None
    video_tag = video_match.group(0)
    assert "playsinline" in video_tag
    assert "muted" in video_tag
    assert "autoplay" in video_tag


def test_browser_vision_and_scoring_engines_expose_required_seams() -> None:
    vision_js = (FRONTEND / "vision-engine.js").read_text(encoding="utf-8")
    scoring_js = (FRONTEND / "scoring-engine.js").read_text(encoding="utf-8")
    app_js = (FRONTEND / "app.js").read_text(encoding="utf-8")

    for symbol in (
        "DartVision",
        "pixelToPolar",
        "pointToScore",
        "computeHomography",
        "buildWarpLut",
        "BrowserCaptureStateMachine",
        "detectDartTipFromMask",
        "suppressTouch",
        "6.35",
        "15.9",
    ):
        assert symbol in vision_js

    for radius_pattern in (r"\b99(?:\.0)?\b", r"\b107(?:\.0)?\b", r"\b162(?:\.0)?\b", r"\b170(?:\.0)?\b"):
        assert re.search(radius_pattern, vision_js) is not None

    for symbol in (
        "DartScoring",
        "CheckoutGuide",
        "BrowserScoringEngine",
        "recordDart",
        "patchDart",
        "undoLastDart",
        "nextTurn",
        "getState",
        "toArchive",
        "fromArchive",
    ):
        assert symbol in scoring_js

    # Anti-Slop & XSS-Hygiene in allen Frontend-JS-Modulen
    for js_text in (vision_js, scoring_js, app_js):
        assert "innerHTML" not in js_text
        assert "outerHTML" not in js_text
        assert "\u2013" not in js_text
        assert "\u2014" not in js_text


def test_fastapi_serves_relative_pwa_assets_with_valid_js_mime(tmp_path: Path) -> None:
    settings = AppSettings(data_dir=tmp_path / "data")
    client = TestClient(create_app(settings=settings))

    for asset_path in (
        "/",
        "/style.css",
        "/app.js",
        "/vision-engine.js",
        "/scoring-engine.js",
        "/checkouts.json",
        "/manifest.json",
        "/sw.js",
        "/icon.svg",
    ):
        res = client.get(asset_path)
        assert res.status_code == 200, f"Asset fehlgeschlagen: {asset_path}"

    sw_res = client.get("/sw.js")
    assert "javascript" in sw_res.headers.get("content-type", "").lower()


def test_github_pages_workflow_deploys_frontend() -> None:
    pages_wf = ROOT / ".github" / "workflows" / "pages.yml"
    assert pages_wf.is_file()
    content = pages_wf.read_text(encoding="utf-8")
    assert "actions/upload-pages-artifact" in content
    assert "actions/deploy-pages" in content
    assert "path: frontend" in content
