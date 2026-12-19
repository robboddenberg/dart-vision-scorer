---
titel: Session-State & Handoff
projekt: dart-vision-scorer
stand: 2026-12-19
phase: Phase 4C abgeschlossen (Standalone Mobile Vision PWA verifiziert & bereit für GitHub Pages)
---

# docs/SESSION-STATE.md: Aktueller Stand & Handoff

## 1. Status-Überblick

- **Aktuelle Phase:** Phase 4 (`DART-PHASE-4-MOBILE-VISION-PWA`, Dual-Mode Standalone Handy-PWA + GitHub Pages) vollständig abgeschlossen und durch `Gemini Carbon (High)` mit **`[accepted]`** abgenommen.
- **Abnahme-Belege:**
  - `verify_receipt.py verify`: `[accepted] DART-PHASE-4-MOBILE-VISION-PWA` (`protected_integrity.ok = true`, alle 8 `protected_files` unverändert)
  - `pytest -v`: `46 passed` (`0` Fehler, `0` Skips)
  - `ruff check backend`: `All checks passed!`
  - `mypy --strict backend tests`: `Success: no issues found in 29 source files`
  - **Hygiene & Security-Scan:** `61` Repo-Dateien geprüft, `0` Funde.
  - **Standalone-PWA-Live-Check ohne Python-Backend (`390x844`):** `Standalone-PWA`-Erkennung, `301 Double-Out` -> `170` Rest -> grüne Checkout-Badges `T20` `T20` `Bull` sowie `localStorage`-Persistenz nach Reload mit `0` Console-Errors bestätigt.

## 2. Veröffentlichter Funktionsumfang (v0.2.0 Dual-Mode PWA)

- **Standalone Mobile Vision PWA (`frontend/`):**
  - Rückkamera (`facingMode: environment`, `<video playsinline muted autoplay>`, ohne `display: none` im `Oche`-Tab für iOS Safari) + Screen Wake Lock + iOS-Audio-Unlock.
  - 4-Punkt-Tap-Kalibrierung direkt auf dem Kamerabild mit 3x-Zoom-Lupe (Ziehen bis zum Loslassen), exakter Letterbox-Projektion (`getVideoRenderBox`), reiner JS-Homography + vorgerechneter ROI-Warp-LUT.
  - Dual-Referenz, `BrowserCaptureStateMachine` mit `1200 ms` Touch-Wackel-Schutz, singularitätsfreier 2x2-PCA-Spitzen-Heuristik und WDF-Polar-Mapping.
  - 1:1-Turnier-Engine (`501`/`301` Double-Out, Legs, Bust, Replay-Undo/`PATCH`, 3-Dart-Average, `checkouts.json` für 3/2/1 Darts, `localStorage`).
  - Installierbare PWA (`manifest.json`, `sw.js` mit `/api/`-Bypass) und automatisches Deployment über `.github/workflows/pages.yml` nach `https://robboddenberg.github.io/dart-vision-scorer/`.
- **Lokaler Python/FastAPI-Modus (`backend/`):** Unverändert kompatibel unter `http://127.0.0.1:8000` (`start.ps1` / Docker).

## 3. Nächster Praxisschritt am Winmau Blade 5

1. Auf dem iPhone `https://robboddenberg.github.io/dart-vision-scorer/` in Safari öffnen (optional *Teilen -> Zum Home-Bildschirm*).
2. iPhone auf den Dreifuß stellen (Rückkamera frontal/leicht versetzt aufs Board, Display Richtung Oche).
3. Im Tab `Kamera` auf `Kamera starten` und `4-Punkt-Tap` tippen, die 4 Drahtkreuzungen (`20/1`, `6/10`, `3/19`, `11/14`) mit der 3x-Lupe anvisieren und danach in den `Oche`-Tab wechseln.
