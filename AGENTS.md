# AGENTS.md: dart-vision-scorer

> [!IMPORTANT]
> **Prefix-Caching-Regel:** Diese Datei bleibt kompakt, stabil und frei von flüchtigen Status-Logs. Laufender Fortschritt gehört ausschließlich in [docs/SESSION-STATE.md](./docs/SESSION-STATE.md).

## 1. Projektziel & Scope-Gate (MVP Rev. 4.1 + Phase 4 Dual-Mode PWA)

Steeldart-Vision-Web-App (Public Repo `robboddenberg/dart-vision-scorer`) für automatische Punktezählung inklusive Live-Overlay, 4-Punkt-Homography, Einzelwurf-Sprachausgabe, dynamischem Checkout-Guide und manuellem Ein-Klick-Override. Läuft im **Dual-Mode**:
- **Lokal mit Laptop/PC:** Python/FastAPI (`127.0.0.1:8000`) mit OpenCV-Stream und atomarer JSON-Persistenz.
- **Standalone auf dem Handy über GitHub Pages (ohne Laptop):** Installierbare HTTPS-PWA (`frontend/`), die die Rückkamera (`facingMode: "environment"`) auf einem Dreifuß direkt im Browser per HTML5 `<canvas>` auswertet (`vision-engine.js`, `scoring-engine.js`, `checkouts.json`, `localStorage`).

**Strikt im MVP:**
- Turnierregeln `501` und `301` (Double-Out), frei wählbare Leg-Anzahl (`First to X` / `Best of X`), 1 bis 4 Spieler, wechselnder Anwurf, Bust-Logik, 3-Dart-Average, Event-basiertes Undo über Zug-Grenzen.
- 4 entkoppelte Backend-Module (`backend/capture/`, `backend/calibration/`, `backend/detection/`, `backend/scoring/`), `backend/storage.py` und `backend/api/`.
- Obsidian Dark Anti-Slop-UI (`frontend/`), sofortige Einzelwurf-Ansage per `window.speechSynthesis` (mit `speechSynthesis.cancel()`), dynamischer Checkout-Guide (`checkouts.json` für 3/2/1 Darts ab 170) und manueller Eingabe-Fallback.

**Strikt gesperrt im MVP (Parkplatz):** Straight-Out, Cricket, Around the Clock, Bob's 27, Dartbot, Spielerprofile mit Langzeit-Statistik, Treffer-Heatmap.

## 2. Verbindliche Dokumente & Verträge

| Dokument | Zweck |
| :--- | :--- |
| [docs/CONSTRAINTS.md](./docs/CONSTRAINTS.md) | Harte Leitplanken, Schwellenwerte & Floor-Guard |
| [docs/FEATURE-INVENTAR.md](./docs/FEATURE-INVENTAR.md) | MVP-Module, Test-Seams & gesperrter Parkplatz |
| [docs/ANNAHMEN.md](./docs/ANNAHMEN.md) | Hardware-Ist-Zustand (Winmau Blade 5, LED-Ring, Surround) & CV-Grenzen |
| [docs/DESIGN.md](./docs/DESIGN.md) | Obsidian Anti-Slop-UI, Lesbarkeit aus 2,37 m & A11y-Vertrag |
| [docs/SESSION-STATE.md](./docs/SESSION-STATE.md) | Session-unabhängiger Handoff & nächster Schritt |
| [task.json](./task.json) | Aktiver Abnahme-Vertrag für `verify_receipt.py` |

## 3. 0-%-AI-Zonen (streng deterministischer Code)

Diese Bereiche werden ausschließlich als reine, deterministische Mathematik oder Logik umgesetzt und durch Unit-Tests an den öffentlichen Seams abgesichert:

1. **WDF-Board-Geometrie & Polar-Mapping** (`backend/calibration/`): Exakte Millimeter-Radien auf 600x600 px (`R_OUTER = 250.0 px`) und Segment-Reihenfolge `[20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]`.
2. **Turnier-Regel-Engine & Checkout-Lookup** (`backend/scoring/`): 501/301 Double-Out, Bust-Erkennung, Leg-Wertung, Event-basiertes Undo, `checkouts.json` ohne Bogey-Zahlen.
3. **Atomare Persistenz** (`backend/storage.py`): `tempfile` + `flush` + `os.fsync` + `os.replace`, Backup-Rotation `.bak.1` bis `.bak.5`, optimistischer Lock (`meta.revision` / `if_revision` -> HTTP `409 Conflict`).
4. **Schnittstellen- & Sicherheitsgrenzen** (`backend/api/`): Pydantic v2 ohne Ellipsis (`...`), `Annotated[..., Depends(...)]`, Default-Binding `127.0.0.1`, `max_body_size` auf Upload-Endpunkten, keine PII in Logs.

## 4. Arbeitsablauf & Verifikation ("Make It Prove It")

1. **Seam-TDD vor Produktivcode:** Zuerst fehlschlagende `pytest`-Tests an den öffentlichen Seams schreiben (`tests/`), dann `verify_receipt.py baseline` erstellen.
2. **Kein Selbst-Abnehmen:** Nach der Umsetzung prüft ein unabhängiger Verifier (`verify_receipt.py verify` + `git diff` + `pytest -v`). Geschützte Dateien aus `task.json` (`protected_files`) dürfen niemals geändert werden.
3. **Visuelles Gate:** Nach UI-Änderungen ist ein Browser-Check / Screenshot gegen [docs/DESIGN.md](./docs/DESIGN.md) verpflichtend.
4. **Stil- & Repo-Hygiene:** Deutsche UI- und Doku-Texte in `du`-Form mit echten Umlauten (`ä, ö, ü, ß`), niemals Gedankenstriche (En-Dash oder Em-Dash), keine Emojis im UI, keine Secrets, keine lokalen Windows-Pfade, kein `data/`, keine Videos oder Kamerabilder im Git-Repository.
