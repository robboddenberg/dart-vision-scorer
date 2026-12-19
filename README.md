# dart-vision-scorer

Steeldart-Vision-Web-App (MVP Rev. 4.1 + Phase 4 Dual-Mode PWA) zur automatischen Punktezählung mit 4-Punkt-Homography, deterministischem WDF-Polar-Mapping, 501/301 Double-Out-Turnier-Engine, sofortiger Einzelwurf-Sprachausgabe, dynamischem Checkout-Guide und Obsidian Anti-Slop-UI.

## 1. Dual-Mode: Handy auf Dreifuß (ohne Laptop) oder lokales Python-Backend

1. **Standalone Mobile Vision PWA (GitHub Pages HTTPS, ohne Laptop):**
   - Öffne `https://robboddenberg.github.io/dart-vision-scorer/` direkt auf dem iPhone oder Android-Smartphone (optional über *Zum Home-Bildschirm* als Vollbild-PWA installieren).
   - Stelle das Smartphone auf einen Dreifuß: Die **Rückkamera** (`facingMode: environment`) filmt dein Winmau Blade 5, während das **Display** Richtung Oche/Spieler zeigt.
   - Die komplette 4-Punkt-Tap-Kalibrierung (inkl. 3x-Zoom-Lupe), JS-Homography, ROI-Maske, State Machine (mit `1200 ms` Touch-Wackel-Schutz), Spitzen-Heuristik, 501/301-Engine, Audio-Caller und `localStorage`-Speicherung laufen direkt im Browser.
2. **Lokaler Laptop-/PC-Modus (`127.0.0.1:8000`):**
   - Über `start.ps1` oder Docker läuft zusätzlich das Python/FastAPI-Backend mit OpenCV-Stream (`cv2.VideoCapture`), atomarer JSON-Persistenz (`data/*.json` + `.bak.1..5`) und WebSocket `/ws/live`. Die App erkennt `./api/health` automatisch.

## 2. Kernfunktionen

- **Deterministische WDF-Board-Geometrie:** 4-Punkt-Homography auf die Drahtgitter-Schnittpunkte `20/1`, `6/10`, `3/19` und `11/14` am äußeren Double-Ring (`600x600 px`, `R_OUTER = 250.0 px`), kreisförmige ROI-Maske (`r = 265 px`) gegen Surround und LED-Ring, exakte WDF-Radien (`6.35`, `15.9`, `99.0`, `107.0`, `162.0`, `170.0 mm`).
- **Capture-State-Machine & Dual-Referenz:** Zustände `IDLE`, `MOTION_DETECTED`, `SETTLING` (`300 ms`), `SCORING`, `AWAITING_CLEAR`; getrenntes `empty_board_ref` (Drift-Ausgleich) und `prev_dart_ref` (Isolation von Dart 2 & 3); Bounce-Out-, Hand- und Touch-Wackel-Filter.
- **Turnier-Regel-Engine & Checkout-Guide:** `501` und `301` (Double-Out), `First to X` / `Best of X` (ungerade Leg-Anzahl), 1 bis 4 Spieler, wechselnder Anwurf, sofortiger Bust-Abbruch, Replay-basiertes Undo und Ein-Klick-Korrektur über Zug- und Leg-Grenzen, 3-Dart-Average sowie statische Checkout-Tabelle (`checkouts.json`) für 3, 2 und 1 verbleibende Darts ab 170 (ohne Bogey-Zahlen).
- **Obsidian Anti-Slop-UI:** Kontraststarker Dark Mode (`#0B0D11` / `#12151C`) + Light-Mode-Toggle, `1px` Hairlines, `tabular-nums`, Restscore und Checkout-Badges aus 2,37 m lesbar, `1.75px` Stroke-SVGs (ohne Emojis), Touch-Ziele mindestens `44px`, sofortige Einzelwurf-Sprachausgabe per `window.speechSynthesis` (inkl. iOS-Audio-Unlock).

## 3. Schnellstart (Lokal auf Windows / Linux / macOS)

### Option A: Windows PowerShell (`start.ps1`)

```powershell
.\start.ps1
```

Öffne danach `http://127.0.0.1:8000` im Browser. Standardmäßig bindet der Server strikt an `127.0.0.1`. Eine LAN-Freigabe erfolgt nur explizit über `.\start.ps1 -BindHost 0.0.0.0 -AllowLan`.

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
