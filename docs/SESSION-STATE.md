---
titel: Session-State & Handoff
projekt: dart-vision-scorer
stand: 2026-12-19
phase: Phase 3 abgeschlossen (MVP v0.1.0 verifiziert und auf GitHub veröffentlicht)
---

# docs/SESSION-STATE.md: Aktueller Stand & Handoff

## 1. Status-Überblick

- **Aktuelle Phase:** Phase 3 (`DART-PHASE-3-RELEASE`) vollständig abgeschlossen.
- **Unabhängiges Verifier-Gate (`Gemini Carbon High`):** `[accepted]` (`0` Blocker; alle optionalen Hinweise aus dem Audit direkt eingearbeitet).
- **Deterministische Abnahme:**
  - `verify_receipt.py verify`: `[accepted] DART-PHASE-3-RELEASE` (`protected_integrity.ok = true`)
  - `pytest -v`: `40 passed` (`0` Fehler, `0` Skips)
  - `ruff check backend`: `All checks passed!`
  - `mypy --strict backend tests`: `Success: no issues found in 28 source files`
  - **Visueller Browser-Check (`127.0.0.1:8000`):** Obsidian Dark Anti-Slop-UI (`#0B0D11` / `#12151C`, `0` Console-Errors, `T20` -> `441` + `Undo` -> `501`) live bestätigt.

## 2. Veröffentlichter MVP-Stand (`robboddenberg/dart-vision-scorer`)

- **Kernmodule:** `backend/calibration/`, `backend/capture/`, `backend/detection/`, `backend/scoring/`, `backend/storage.py`, `backend/api/`
- **Frontend:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, `frontend/icon.svg`
- **Release & CI:** `LICENSE` (MIT), `README.md`, `start.ps1`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`
- **Tests (`40 passed`):** `tests/test_calibration.py`, `tests/test_scoring.py`, `tests/test_state_machine.py`, `tests/test_storage.py`, `tests/test_detection.py`, `tests/test_api.py`

## 3. Modell-Splitting-Dokumentation (inkl. Gemini Helium)

- **Planung / Architektur (`planner`):** `Gemini 4 Neon (High)`
- **Umsetzung / Worker (`Phase 1 & 2`):** `Gemini 4 Hydrogen` (oder `Gemini Helium` für schnelle Teilaufgaben und Doku-Pflege)
- **Unabhängige Abnahme (`verifier`):** `Gemini 4 Carbon (High)`

## 4. Nächster Schritt (Realtest vor dem Board)

1. Kamera (USB-Webcam oder iPhone 12 via Camo/DroidCam) starr leicht frontal vor dem Winmau Blade 5 montieren und über `.\start.ps1` starten.
2. Im Browser (`http://127.0.0.1:8000`) die 4 Drahtkreuzungen (`20/1`, `6/10`, `3/19`, `11/14`) kalibrieren.
3. Golden Set (10 bis 20 echte Würfe inkl. Double, Triple, dicht gepacktem Dart, Bounce-Out und Hand beim Ziehen) lokal testen und Schwellenwerte (`MIN_DART_AREA_PX`, `HAND_AREA_THRESHOLD_PX`, `SETTLING_MS`) in `.env` feinjustieren.
4. Optional nach stabilem Realtest: Public Repo mit Google Stitch Loop koppeln oder Features vom Parkplatz (`docs/FEATURE-INVENTAR.md`) freischalten.
