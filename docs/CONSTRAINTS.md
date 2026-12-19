---
titel: Verbindliche Leitplanken & Floor-Guard
projekt: dart-vision-scorer
stand: 2026-12-19
status: verbindlich
tags:
  - constraints
  - floor-guard
  - qa
  - security
---

# docs/CONSTRAINTS.md: Leitplanken & Floor-Guard

> [!IMPORTANT]
> **Weakened-Bar-Verbot (Floor-Guard):** Kein Agent darf die Qualitätslatte still absenken. Jede Abweichung erfordert eine explizite schriftliche Freigabe durch den Projektinhaber.

## 1. Unveränderliche Floor-Guard-Verbote

Strikt verboten in jedem Commit und jedem Patch:
- Gelöschte, auskommentierte oder per `pytest.mark.skip` / `xfail` deaktivierte Tests.
- Entfernte oder abgeschwächte Assertions in bestehenden Tests.
- Neue Linter- oder Typ-Unterdrückungen (`# noqa`, `# type: ignore`, `# pragma: no cover`, `@ts-ignore`).
- Abgesenkte Schwellenwerte oder gestrichene Anforderungen in dieser Datei.
- Leere Stub-Implementierungen (`pass`, `NotImplementedError`, leere `except`-Blöcke, Dummy-Rückgaben in Kernmodulen).
- Veränderungen an Dateien in `protected_files` eines aktiven `task.json`-Vertrags.

## 2. Deterministische Fach- & Geometrie-Grenzen (0-%-AI-Zonen)

| Bereich | Harte Vorgabe / Schwellenwert |
| :--- | :--- |
| Normierte Board-Größe | Exakt `600 x 600 px`, Zentrum `(300.0, 300.0)` |
| Äußerer Double-Ring (`170.0 mm`) | Exakt `R_OUTER = 250.0 px` (`50 px` Rand für Misses) |
| WDF-Radien (Vergleich in `mm` via `r_mm = r_px * 170.0 / 250.0`) | Inner Bull `[0.0, 6.35]`, Outer Bull `(6.35, 15.9]`, Inner Single `(15.9, 99.0]`, Triple `(99.0, 107.0]`, Outer Single `(107.0, 162.0]`, Double `(162.0, 170.0]`, Miss `> 170.0` |
| Segment-Reihenfolge (im Uhrzeigersinn ab 12 Uhr = `0.0 Grad`, alle 20 Segmente links-inklusiv `[start, end)`) | `[20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]`, je `18.0 Grad` (`20` auf `[351.0, 360.0) U [0.0, 9.0)`, exaktes Zentrum `(300.0, 300.0)` liefert `theta_deg = 0.0`) |
| Kreisförmige ROI-Maske | Radius `265 px` um `(300, 300)` (blendet Winmau Xtreme Surround & LED-Ring aus) |
| Spielmodi & Legs im MVP | Ausschließlich `501` und `301` (Double-Out), 1 bis 4 Spieler; `First to X` (`X >= 1`, `legs_to_win = X`), `Best of X` (`X >= 1` und zwingend ungerade, `legs_to_win = X // 2 + 1`); Anwurf-Rotation `starter = leg_index % num_players`, neues Leg startet nach Checkout automatisch |
| Bust-Regel & 3-Dart-Average | Rest `< 0`, Rest `== 1` oder Rest `== 0` ohne `Double` / `Inner Bull` (50) beendet die laufende Aufnahme sofort (Score zurück auf Aufnahmestart). 3-Dart-Average = `(gewertete_punkte / geworfene_darts) * 3.0` (Bust-Aufnahme zählt mit `3` Darts und `0` Punkten; Checkout zählt reale Dart-Anzahl `1..3`) |
| Event-Undo, Korrektur & `next-turn` | Match-Zustand wird deterministisch per Replay aus `list[DartEvent]` berechnet. Undo rollt über Zug-, Leg- und Match-Grenzen zurück; `PATCH` ersetzt das Event und replayed das Match vollständig. `next-turn` füllt offene Slots der aktiven Aufnahme mit `Miss` (`0`) auf |
| Checkout-Tabelle | Deterministisches `checkouts.json` ab Rest `170` bis `2` für `3`, `2` und `1` verbleibende Darts (Labels: `T1..T20`, `D1..D20`, `S1..S20`, `25`, `Bull`). `null` für 3-Dart-Bogeys (`169, 168, 166, 165, 163, 162, 159`), 2-Dart-Unmöglichkeiten (`> 110` sowie `109, 108, 106, 105, 103, 102, 99`) und 1-Dart-Unmöglichkeiten (alles außer gerade `2..40` und `50`) |

## 3. Backend-, API- & Datenhaltungs-Constraints

- **Pydantic v2:** Typisierte Verträge (`RawFrame`, `NormalizedHit`, `DartScore`, `DartEvent`, API-Payloads) strikt ohne Ellipsis (`...`) als Default-Wert. Pflichtfelder werden ohne Default oder mit `Field()` ohne `...` deklariert.
- **FastAPI-Standard:** Dependencies und Parameter strikt mit `Annotated[..., Depends(...)]` bzw. `Annotated[..., Query(...)]` / `Path(...)`.
- **Upload-Schutz:** Harte Größenbegrenzung `max_body_size` über ASGI-Middleware / Streaming-Limit (gemappt auf `MAX_UPLOAD_BYTES`, Standard `5 MiB` / `5_242_880` Bytes) auf allen Upload-Endpunkten (`POST /api/capture/frame` nimmt rohe `image/jpeg` oder `image/png` Bytes entgegen) -> HTTP `413 Payload Too Large` vor Vollpufferung.
- **Netzwerk-Sicherheit:** Standard-Bindung strikt auf `127.0.0.1` (`HOST=127.0.0.1`). LAN-Bindung (`0.0.0.0`) ausschließlich über explizites Opt-in (`ALLOW_LAN=true`).
- **Atomare Persistenz:** `data/calibration.json` und `data/sessions.json` werden unter einem Prozess-Lock (`threading.Lock`) ausschließlich atomar geschrieben (`tempfile` im Zielordner + `flush` + `os.fsync` + `os.replace`) mit rotierenden Backups `.bak.1` bis `.bak.5`. Erst-Save einer noch nicht existierenden Datei erwartet `if_revision == 0`.
- **Optimistisches Locking:** Jede schreibende Persistenz-Operation (inkl. `POST /api/match`) prüft `if_revision` gegen `meta.revision` im Persistenz-Envelope (`StorageEnvelope[T]`). Bei Konflikt zwingend HTTP `409 Conflict` statt stillem Überschreiben.
- **State Machine:** Explizite Zustände `IDLE`, `MOTION_DETECTED`, `SETTLING`, `SCORING`, `AWAITING_CLEAR`; injizierbare Zeitquelle (`timestamp_ms: int`) für deterministische Tests ohne `sleep`; erneute Bewegung in `SETTLING` setzt den `300 ms`-Timer zurück; nach Dart 3, Bust oder Leg-Finish folgt `AWAITING_CLEAR`; Rückkehr zu `IDLE` erst nach stabiler Übereinstimmung mit `empty_board_ref` für `settling_ms` (inkl. Drift-Update).

## 4. UI/UX-, A11y- & Anti-Slop-Constraints

- **Obsidian Dark Mode Standard:** Hintergrund `#0B0D11`, Cards `#12151C`, feine `1px` Hairlines (`rgba(255,255,255,0.08)`), Radien `8px..10px` (Controls) und `12px..16px` (Cards); optionaler Light-Mode-Toggle (`#F7F8FA` / `#FFFFFF`).
- **Anti-Slop-Verbote:** Keine Purple-to-Indigo-Gradients, kein Card-in-Card-Nesting mit schweren Drop-Shadows, keine dekorativen Icon-Boxen, keine Entwickler-Regel-Banner im UI.
- **100 % Emoji-Verbot:** Niemals System-Emojis als UI-Assets; ausschließlich einheitliche `1.75px` Stroke-SVGs im Lucide-Stil.
- **Lesbarkeit & Typografie:** `font-variant-numeric: tabular-nums` auf Restscore, Averages, Checkout-Badges und Treffern; Restscore groß genug für 2,37 m Abstand; Touch-Ziele mindestens `44px x 44px`.
- **Audio-Caller:** Sofortige Einzelwurf-Ansage per `window.speechSynthesis` mit zwingendem `speechSynthesis.cancel()` vor jeder neuen Ansage; Gesamtaufnahme-Ansage nach Dart 3 / Bust / Finish; Stummschalten-Toggle + Sprachwahl (`DE`/`EN`) in der Top-Bar.
- **XSS-Schutz:** Alle dynamischen Texte (Spielernamen, Labels, Status) strikt per `textContent` oder sicherem Escaping rendern (kein ungesichertes `innerHTML`).

## 5. Datenschutz, Public-Repo-Hygiene & Stil

- **Zero-PII & Public-Repo-Schutz:** Keine Secrets, keine API-Keys, keine lokalen Dateipfade (z. B. Windows-Laufwerkspfade), kein `data/`, keine `.bak.*`, keine Videos, keine rohen Kamerabilder im Git-Repository oder in Logs.
- **Sprache & Typografie:** Deutsch in `du`-Form mit echten Umlauten (`ä, ö, ü, ß`). Niemals Gedankenstriche (En-Dash oder Em-Dash) in UI, Code-Kommentaren oder Dokumentation.
- **Verifikations-Gate:** `pytest -v` muss `0` Fehler und `0` Regressionen melden; `verify_receipt.py verify` muss `[accepted]` liefern; UI-Änderungen erfordern visuellen Browser-Nachweis.

## 6. Dual-Mode-PWA & Mobile-Vision-Constraints (Phase 4)

- **Relative Pfade & Service-Worker-Grenze (GitHub-Pages-Kompatibilität):** `frontend/index.html`, `frontend/app.js`, `frontend/manifest.json` und `frontend/sw.js` verwenden für Assets ausschließlich relative `./`-Pfade (kein hartes `/static/...`). `sw.js` schließt Nicht-`GET`- und `/api/`-Requests strikt vom Caching aus; FastAPI setzt explizit `application/javascript` für `.js` (Windows-MIME-Fix) und `Cache-Control: no-cache` auf `/sw.js`.
- **Parität der 0-%-AI-Zonen:** `frontend/checkouts.json` ist byte-identisch mit `backend/scoring/checkouts.json`; `frontend/vision-engine.js` (`window.DartVision`) und `frontend/scoring-engine.js` (`window.DartScoring`) verwenden dieselben WDF-Radien, Segment-Reihenfolgen, Double-Out-/Bust-Regeln und `1200 ms` Touch-Wackel-Schutz (auf `pointerdown`/`touchstart`).
- **iOS-Safari-Pflichtregeln:** Kamera-Video zwingend mit `playsinline`, `muted` und `autoplay` sowie `facingMode: { ideal: "environment" }`; im `Oche`-Tab niemals per `display: none` ausblenden (stattdessen `1x1 px`, `opacity: 0.01`, `pointer-events: none`); Kalibrierfläche mit `touch-action: none` und exaktem `clientToVideoCoords()`-Mapping; Wake Lock mit `visibilitychange`-Re-Acquire; Audio-Unlock per Nutzerklick (`new SpeechSynthesisUtterance(" ")`, `volume = 0`).
- **Keine externen Schwergewichts-CDN-Downloads:** Keine 10-MB-OpenCV.js-WASM-Downloads und keine externen Tracker; die komplette Vision- und Scoring-Logik läuft lokal im Browser aus dem Repository.
