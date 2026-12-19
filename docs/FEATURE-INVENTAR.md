---
titel: Feature-Inventar & Test-Seams (MVP Rev. 4.1)
projekt: dart-vision-scorer
stand: 2026-12-19
status: freigegeben-fuer-phase-1
tags:
  - feature-inventar
  - test-seams
  - mvp
---

# docs/FEATURE-INVENTAR.md: MVP-Umfang & Test-Seams

Dieses Dokument trennt verbindlich zwischen dem freigegebenen **MVP (Rev. 4.1)** und dem gesperrten **Parkplatz** und benennt alle öffentlichen Test-Seams für Seam-TDD vor dem ersten Code.

## 1. Freigegebener MVP-Scope (4 Backend-Module + Storage + API + UI)

| Modul / Schicht | Kernfunktionen (MVP) | Öffentlicher Test-Seam |
| :--- | :--- | :--- |
| `backend/models.py` | Typisierte Pydantic-v2-Verträge ohne Ellipsis (`...`): `RawFrame`, `NormalizedHit`, `DartScore`, `DartEvent`, `CalibrationConfig`, `MatchConfig`, `MatchState`, `CheckoutSuggestion`, `StorageMeta`, `StorageEnvelope[T]`, `SessionArchive` | Modell-Validierung & Serialisierung |
| `backend/config.py` | Typisierte `AppSettings` (`pydantic-settings`) für `HOST`, `PORT`, `ALLOW_LAN`, `CAMERA_SOURCE`, `MAX_UPLOAD_BYTES`, `DATA_DIR`, `SETTLING_MS` | `get_settings()` |
| `backend/calibration/` | 4-Punkt-Homography auf äußere Double-Drahtkreuzungen (`600x600 px`, `R_OUTER = 250.0 px`), kreisförmige ROI-Maske (`r = 265 px`), deterministisches Polar-Mapping nach WDF-Radien | `CalibrationEngine` (`compute_homography`, `warp_frame`, `build_roi_mask`, `pixel_to_polar`, `point_to_score`) |
| `backend/capture/` | OpenCV-Stream (`FrameSource`-Protokoll für Webcam/MJPEG + Test-Stub), explizite State Machine (`IDLE`, `MOTION_DETECTED`, `SETTLING`, `SCORING`, `AWAITING_CLEAR`), duales Referenz-Management (`empty_board_ref`, `prev_dart_ref`), Bounce-Out- und Hand-Filter | `CaptureStateMachine` (`step(motion_area_px, diff_to_empty_px, timestamp_ms, dart_count_in_turn)`), `DualReferenceManager` (`set_empty_ref`, `update_prev_dart_ref`, `reset_to_empty`), `FrameSource` |
| `backend/detection/` | Abstraktes Detektor-Interface + MVP-Differenzdetektor (`cv2.absdiff` auf 600x600 ROI, adaptiver Schwellenwert, morphologisches Closing, größte neue Kontur, PCA/`minAreaRect` Spitzen-Heuristik über Konturbreite) | `BaseDartDetector`, `DiffDartDetector` (`detect(ref_frame, current_frame, roi_mask) -> list[NormalizedHit]`) |
| `backend/scoring/` | Turnierregeln `501`/`301` Double-Out, frei wählbare Legs (`First to X` / `Best of X`), 1 bis 4 Spieler, wechselnder Anwurf, Bust-Logik, Event-basiertes Undo über Zug-/Leg-Grenzen, 3-Dart-Average, dynamischer Checkout-Guide (`checkouts.json` für 3/2/1 Darts ab 170) | `ScoringEngine` (`record_dart`, `patch_dart`, `undo_last_dart`, `next_turn`, `get_state`), `CheckoutGuide` (`suggest(remaining, darts_left) -> list[str] | None`) |
| `backend/storage.py` | Atomares JSON-Speichern (`tempfile` + `flush` + `os.fsync` + `os.replace`) unter `threading.Lock` für `data/calibration.json` und `data/sessions.json`, Backup-Rotation `.bak.1..5`, `meta.revision` / `if_revision` (`0` bei Erst-Save) -> `RevisionConflictError` (HTTP `409`) | `AtomicJsonStore` (`load`, `save`, `list_backups`) |
| `backend/api/` | FastAPI-App (`127.0.0.1`-Default, `Annotated` Dependencies, ASGI-`max_body_size`), REST-Endpunkte für Match, Kalibrierung, Override/Undo, Frame-Upload-Fallback (`image/jpeg`/`image/png`), WebSocket `/ws/live` (`{type, timestamp_utc, payload}`) | FastAPI-Routen via `TestClient` & WebSocket-Client |
| `frontend/` | Obsidian Anti-Slop-UI (`index.html`, `app.js`, `style.css`, `icon.svg`), Match-Setup (501/301, Legs, 1 bis 4 Spieler), Live-Overlay & 4-Punkt-Kalibrierung, Restscore aus 2,37 m lesbar, dynamische Checkout-Badges, Ein-Klick-Korrektur je Dart, manueller Matrix-/Numpad-Fallback, sofortige Einzelwurf-Sprachausgabe (`window.speechSynthesis` + `cancel()` + `onend`-Verkettung), Tag/Nacht-Toggle | Stabile `data-testid`-Anker, Browser-Check (`chrome-devtools`) & injizierbare Speech-API |

## 2. Detaillierte Schnittstellen-Verträge (API-Entwurf)

| Methode & Pfad | Aufgabe | Schutz / Statuscodes |
| :--- | :--- | :--- |
| `GET /api/health` | Status von App, Kamera-State und aktiver Kalibrierung | `200 OK` |
| `GET /api/calibration` | Aktive 4-Punkt-Kalibrierung + `meta.revision` laden | `200 OK` |
| `PUT /api/calibration` | 4 Referenzpunkte speichern & Homography neu berechnen | `if_revision` -> `409 Conflict`, Validierung `422` |
| `POST /api/match` | Neues Match starten (`501`/`301`, `first_to`/`best_of`, Leg-Anzahl, 1 bis 4 Spieler) | `if_revision` -> `409 Conflict`, `201 Created` |
| `GET /api/match` | Aktuellen Match-Zustand inkl. aktiver Aufnahme, Checkout-Badges & 3-Dart-Average lesen | `200 OK` |
| `POST /api/match/dart` | Einzelnen Dart manuell verbuchen (Segment + Multiplikator oder Miss) | `if_revision` -> `409 Conflict` |
| `PATCH /api/match/dart/{event_id}` | Ein-Klick-Korrektur eines einzelnen Darts (auch innerhalb laufender Aufnahme) | `if_revision` -> `409 Conflict`, `404` |
| `POST /api/match/undo` | Letztes `DartEvent` über Zug-Grenzen hinweg rückgängig machen | `if_revision` -> `409 Conflict` |
| `POST /api/match/next-turn` | Aufnahme abschließen / nächster Spieler (auch manuell per `Space`) | `if_revision` -> `409 Conflict` |
| `POST /api/capture/frame` | Browser-Fallback: Einzelbild-Upload (`image/jpeg` oder `image/png`) ans Backend senden | ASGI-Streaming `max_body_size` -> `413` |
| `POST /api/capture/recalibrate-ref` | Leere Board-Referenz (`empty_board_ref`) manuell neu erfassen | `200 OK` |
| `WS /ws/live` | Live-Stream (`{type: "state" | "hit" | "match" | "error", timestamp_utc, payload}`) | Lokaler Socket auf `127.0.0.1` |

## 3. Verbindliche Phasen-Aufteilung (Phase 1 bis 3)

| Phase | Scope & Dateigrenzen | Abnahme-Gate |
| :--- | :--- | :--- |
| **Phase 1 (`DART-PHASE-1-CORE`)** | `backend/models.py`, `backend/config.py`, `backend/calibration/`, `backend/capture/state_machine.py`, `backend/capture/reference_manager.py`, `backend/scoring/`, `backend/storage.py` | `verify_receipt.py` mit `tests/test_calibration.py`, `test_scoring.py`, `test_state_machine.py`, `test_storage.py` |
| **Phase 2 (`DART-PHASE-2-VISION-API-UI`)** | `backend/detection/`, `backend/capture/stream.py`, `backend/api/`, `frontend/` | Synthetische Diff-Frame-Tests, FastAPI/WebSocket-E2E-Tests (`tests/test_detection.py`, `tests/test_api.py`), visueller Browser-Check (`chrome-devtools`) |
| **Phase 3 (`DART-PHASE-3-RELEASE`)** | Unabhängiges `verifier`-Gate, Security-Audit, `Dockerfile`, `docker-compose.yml`, `start.ps1`, `.github/workflows/ci.yml`, `LICENSE` (MIT), finale `README.md` | `[accepted]` durch getrenntes Verifier-Modell + Public Push |
| **Phase 4 (`DART-PHASE-4-MOBILE-VISION-PWA`)** | Dual-Mode Standalone iPhone/Android PWA für GitHub Pages (ohne Laptop): `frontend/vision-engine.js` (Rückkamera, 4-Punkt-Tap + Zoom-Lupe, JS-Homography + Warp-LUT, ROI, Dual-Referenz, State Machine + `1200 ms` Touch-Debounce, PCA-Spitzen-Heuristik, WDF-Mapping), `frontend/scoring-engine.js` (1:1-Parität zu Python + `localStorage`), `frontend/checkouts.json`, `frontend/manifest.json`, `frontend/sw.js`, Mobile-Oche-Ansicht, relative `./`-Pfade in `backend/api/app.py` & `frontend/`, `.github/workflows/pages.yml` | `tests/test_pwa_parity.py` + volle `pytest`-Suite (`0` Regressionen) + mobiler Browser-Check (Viewport `390x844`, Standalone-Modus + Kalibrier-UI) |

### Öffentliche Test-Seams für Phase 4 (`frontend/`)

| Datei | Verbindliche öffentliche Seams / Exports (`window.DartVision` / `window.DartScoring`) |
| :--- | :--- |
| `frontend/vision-engine.js` | `WDF_RADII_MM`, `SEGMENT_ORDER`, `pixelToPolar(x, y)`, `pointToScore(x, y, source)`, `computeHomography(srcPts, dstPts)`, `buildWarpLut(...)`, `BrowserCaptureStateMachine` (inkl. `suppressTouch(nowMs, durationMs = 1200)`), `detectDartTipFromMask(...)` |
| `frontend/scoring-engine.js` | `CheckoutGuide` (`suggest(remaining, dartsLeft)`), `BrowserScoringEngine` (`recordDart`, `patchDart`, `undoLastDart`, `nextTurn`, `getState`, `toArchive`, `fromArchive`) |
| `frontend/app.js` | Automatische Backend-Erkennung (`./api/health`, `1200 ms` Timeout) mit Fallback auf Standalone-Modus, iOS-Safari `playsinline muted autoplay` + Wake Lock + Audio-Unlock, Mobile-Tabs (`Oche`, `Kamera`, `Eingabe`) |

## 4. Strikter Parkplatz (gesperrt bis nach stabilem MVP)

> [!WARNING]
> **Kein Scope-Creep:** Keines der folgenden Features darf in Phase 1 bis 3 angebaut, verstubbt oder im UI als "Coming Soon"-Attrappe angelegt werden.

- Weitere Spielmodi: Straight-Out, Cricket, Around the Clock, Bob's 27.
- Dartbot mit Ziel-Average.
- Spielerprofile mit Langzeit-Statistik (First-9-Avg, Checkout-Quote).
- Visuelle Treffer-Heatmap aus gespeicherten `(x, y)`-Koordinaten.
- ML-Detektor (ONNX/PyTorch) oder 2-Kamera-Triangulation (Architektur bereitet lediglich das Interface `BaseDartDetector` vor).
