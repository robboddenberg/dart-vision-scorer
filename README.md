# dart-vision-scorer

Lokale Steeldart-Vision-Web-App (MVP Rev. 4.1) zur automatischen Punktezählung per Webcam oder MJPEG-Stream mit 4-Punkt-Homography, deterministischem WDF-Polar-Mapping, 501/301 Double-Out-Turnier-Engine, sofortiger Einzelwurf-Sprachausgabe, dynamischem Checkout-Guide und Obsidian Anti-Slop-UI.

## 1. Betriebsmodus & klare Deployment-Grenze

> [!IMPORTANT]
> **Lokale CV-App vs. statisches Scoreboard:** Die vollständige Computer-Vision-Pipeline (OpenCV-Homography, `cv2.absdiff`, State Machine, atomare Persistenz und WebSocket-Live-Stream) läuft **ausschließlich lokal** über Python/FastAPI (`start.ps1` oder Docker). Ein eventuelles separates statisches Hosting (z. B. GitHub Pages) kann konstruktionsbedingt kein Python-CV-Backend ausführen und dient ausschließlich als statisches Offline-Scoreboard.

## 2. Kernfunktionen (MVP Rev. 4.1)

- **Deterministische WDF-Board-Geometrie (`backend/calibration/`):** 4-Punkt-Homography auf die Drahtgitter-Schnittpunkte `20/1`, `6/10`, `3/19` und `11/14` am äußeren Double-Ring (`600x600 px`, `R_OUTER = 250.0 px`), kreisförmige ROI-Maske (`r = 265 px`) gegen Surround und LED-Ring, exakte WDF-Radien (`6.35`, `15.9`, `99.0`, `107.0`, `162.0`, `170.0 mm`).
- **Capture-State-Machine & Dual-Referenz (`backend/capture/`):** Zustände `IDLE`, `MOTION_DETECTED`, `SETTLING` (`300 ms`), `SCORING`, `AWAITING_CLEAR`; getrenntes `empty_board_ref` (Drift-Ausgleich) und `prev_dart_ref` (Isolation von Dart 2 & 3); Bounce-Out- und Hand-Filter.
- **Austauschbare Erkennung (`backend/detection/`):** Abstraktes Interface `BaseDartDetector` + MVP-Implementierung `DiffDartDetector` (`cv2.absdiff` + PCA-Kontur-Hauptachse für schmale Spitze vs. breiten Flight).
- **Turnier-Regel-Engine & Checkout-Guide (`backend/scoring/`):** `501` und `301` (Double-Out), `First to X` / `Best of X` (ungerade Leg-Anzahl), 1 bis 4 Spieler, wechselnder Anwurf, sofortiger Bust-Abbruch, Replay-basiertes Undo und Ein-Klick-Korrektur über Zug- und Leg-Grenzen, 3-Dart-Average sowie statische Checkout-Tabelle (`checkouts.json`) für 3, 2 und 1 verbleibende Darts ab 170 (ohne Bogey-Zahlen).
- **Atomare Persistenz (`backend/storage.py`):** Prozess-Lock, `tempfile` + `flush` + `os.fsync` + `os.replace`, rotierende Backups `.bak.1` bis `.bak.5` und optimistischer Revisionsschutz (`if_revision` -> HTTP `409 Conflict`).
- **Obsidian Anti-Slop-UI (`frontend/`):** Kontraststarker Dark Mode (`#0B0D11` / `#12151C`) + Light-Mode-Toggle, `1px` Hairlines, `tabular-nums`, Restscore und Checkout-Badges aus 2,37 m lesbar, `1.75px` Stroke-SVGs (ohne Emojis), Touch-Ziele mindestens `44px`, sofortige Einzelwurf-Sprachausgabe per `window.speechSynthesis` (mit `cancel()` + `onend`-Verkettung) sowie manueller Eingabe-Fallback.

## 3. Schnellstart (Lokal auf Windows / Linux / macOS)

### Option A: Windows PowerShell (`start.ps1`)

```powershell
.\start.ps1
```

Öffne danach `http://127.0.0.1:8000` im Browser. Standardmäßig bindet der Server strikt an `127.0.0.1`. Eine LAN-Freigabe (z. B. fürs Smartphone als Zweitbildschirm) erfolgt nur explizit über `.\start.ps1 -BindHost 0.0.0.0 -AllowLan`.

### Option B: Python direkt (`.venv`)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
python -m backend.api.app
```

### Option C: Docker Compose

```bash
docker compose up --build
```

Der Container bindet den Host-Port per Default ausschließlich auf `127.0.0.1:8000`.

## 4. Qualitätssicherung & Tests

```bash
pytest -v
ruff check backend
mypy backend tests
```

## 5. Projekt-Dokumentation

- [AGENTS.md](./AGENTS.md)
- [docs/CONSTRAINTS.md](./docs/CONSTRAINTS.md)
- [docs/FEATURE-INVENTAR.md](./docs/FEATURE-INVENTAR.md)
- [docs/ANNAHMEN.md](./docs/ANNAHMEN.md)
- [docs/DESIGN.md](./docs/DESIGN.md)
- [docs/SESSION-STATE.md](./docs/SESSION-STATE.md)

## Lizenz

MIT License, siehe [LICENSE](./LICENSE).
