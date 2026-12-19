---
titel: Session-State & Handoff
projekt: dart-vision-scorer
stand: 2026-12-19
phase: Phase 1 abgeschlossen (DART-PHASE-1-CORE akzeptiert)
---

# docs/SESSION-STATE.md: Aktueller Stand & Handoff

## 1. Status-Überblick

- **Aktuelle Phase:** Phase 1 (`DART-PHASE-1-CORE`) vollständig umgesetzt und deterministisch abgenommen.
- **Lokale Toolchain:** Python 3.12.10, `.venv`, Git 2.56.1 und GitHub CLI (`gh`) 2.108.0 sind eingerichtet; lokales Git-Repo auf Branch `main` initialisiert.
- **Abnahme-Beleg:** `verify_receipt.py` lieferte `[accepted] DART-PHASE-1-CORE` (`protected_integrity.ok = true`, `31 passed`, `ruff` & `mypy --strict` ohne Fehler).

## 2. Abgeschlossene Module (Phase 1)

- `backend/models.py` (Pydantic v2 ohne Ellipsis-Defaults)
- `backend/config.py` (`AppSettings`, striktes `127.0.0.1`-Default-Binding)
- `backend/calibration/geometry.py` & `backend/calibration/homography.py` (WDF-Radien, Polar-Mapping, 4-Punkt-Homography, ROI-Maske)
- `backend/capture/state_machine.py` & `backend/capture/reference_manager.py` (State Machine, Bounce-Out-/Hand-Filter, Dual-Referenz-Manager)
- `backend/scoring/checkouts.json`, `backend/scoring/checkouts.py` & `backend/scoring/engine.py` (501/301 Double-Out, Legs, Replay-Undo/`PATCH`, 3-Dart-Average, 169 dart-sensitive Checkout-Einträge)
- `backend/storage.py` (`AtomicJsonStore` mit Prozess-Lock, `fsync`, `.bak.1..5`, `RevisionConflictError` -> HTTP 409)
- Geschützte Seam-Tests: `tests/test_calibration.py`, `tests/test_scoring.py`, `tests/test_state_machine.py`, `tests/test_storage.py` (`31 passed`)

## 3. Modell-Splitting-Hinweis (inkl. Gemini Helium)

- **Planung / Architektur (`planner`):** `Gemini 4 Neon (High)`
- **Umsetzung / Worker (`Phase 1 & 2`):** `Gemini 4 Hydrogen` (oder neu `Gemini Helium` fuer schnelle Teilaufgaben, Routine-Edits und `SESSION-STATE.md`-Pflege)
- **Unabhaengige Abnahme (`verifier`):** `Gemini 4 Carbon`

## 4. Nächster Schritt (Phase 2: `DART-PHASE-2-VISION-API-UI`)

1. Neuen `task.json`-Vertrag für Phase 2 erstellen (`tests/test_detection.py`, `tests/test_api.py`, `docs/CONSTRAINTS.md` geschützt).
2. `backend/detection/` (`BaseDartDetector`, `DiffDartDetector` mit `cv2.absdiff` + Kontur-Hauptachse), `backend/capture/stream.py` (`FrameSource` / OpenCV-Stream) und `backend/api/` (FastAPI, `Annotated` Dependencies, ASGI-`max_body_size`, WebSocket `/ws/live`) implementieren.
3. Obsidian Anti-Slop-Frontend (`frontend/`: `index.html`, `style.css`, `app.js`, `icon.svg`) inkl. Match-Setup, Live-Overlay, 4-Punkt-Kalibrierung, Ein-Klick-Korrektur, manueller Eingabe-Matrix und `window.speechSynthesis`-Audio-Caller umsetzen und per `chrome-devtools`-Plugin visuell prüfen.
4. Phase 3: Unabhängiges `verifier`-Gate (`Gemini 4 Carbon`), `Dockerfile`, `docker-compose.yml`, `start.ps1`, CI-Workflow, `LICENSE` (MIT) und einmaliger GitHub-Push nach `robboddenberg/dart-vision-scorer` inkl. sauberer Zweit-PC-Abmeldung (`gh auth logout`).
