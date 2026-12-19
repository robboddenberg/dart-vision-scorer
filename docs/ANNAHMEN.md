---
titel: Technische Annahmen, Hardware-Ist-Zustand & Risikogrenzen
projekt: dart-vision-scorer
stand: 2026-12-19
status: verbindlich
tags:
  - annahmen
  - hardware
  - computer-vision
  - wdf
---

# docs/ANNAHMEN.md: Hardware, CV-Grenzen & Architekturentscheidungen

## 1. Hardware- & Umgebungs-Ist-Zustand (Auswertung Referenzbild)

Das physische Ziel-Setup wurde anhand des Referenzbilds ausgewertet und bestimmt direkt die CV-Parameter:

| Komponente | Ist-Zustand | Direkte Konsequenz für den Code |
| :--- | :--- | :--- |
| Dartboard | Winmau Blade 5 (Steeldart, dünner Blade-Draht, WDF-Norm, Segment `20` auf 12 Uhr) | Exakte WDF-Millimeter-Radien (`170.0 mm` äußerer Double-Ring) und Standard-Segmentreihenfolge ab `-9 Grad` bis `+9 Grad` für `20`. |
| Beleuchtung | 360-Grad-LED-Lichtring mit 4 Haltestreben direkt vor dem Board | Sehr gleichmäßige, schattenarme Ausleuchtung der Spielfläche (ideal für `cv2.absdiff`). Bei zu steilem Kamerawinkel verdeckt der schwarze Ring jedoch äußere Felder und Zahlen; die Kamera muss leicht frontal auf festem Stativ sitzen. |
| Surround | Winmau Xtreme Surround mit kontraststarken weißen/gelben Bögen und Schriftzügen (`WINMAU`, `XTREME`) plus Catch-Ring-Aufdrucke (`BLADE 5`) | Harte kreisförmige ROI-Maske (`r = 265 px` um `(300, 300)`) nach Homography blendet Surround und LED-Ring vollständig aus; statische Catch-Ring-Logos werden durch Differenzbildung gegen `prev_dart_ref` eliminiert. |
| Kamera-Anbindung | Windows-PC + USB-Webcam oder iPhone 12 via Camo/DroidCam (Option A) | Primärpfad ist `cv2.VideoCapture` (Webcam-Index oder MJPEG-URL). Option B (`POST /api/capture/frame` mit `max_body_size`) dient als leichter Browser-Fallback ohne HTTPS-Zwang an Tag 1. |

## 2. Computer-Vision-Annahmen (Phase 1 MVP ohne ML)

1. **Starre Kamera-Montage:** Die 4-Punkt-Homography setzt voraus, dass sich die Kamera während eines Matches nicht bewegt. Bei Erschütterung korrigiert der Nutzer über den Ein-Klick-Button `Re-Kalibrieren`.
2. **Duales Referenz-Management:**
   - `empty_board_ref` erkennt das vollständig geräumte Board nach 3 Darts oder Hand-Erkennung und wird nach jedem sauberen Clear aktualisiert (Schutz gegen schleichende Lichtdrift).
   - `prev_dart_ref` wird nach jedem verbuchten Dart aktualisiert, damit Dart 2 und Dart 3 als isolierte Einzelkontur erscheinen.
3. **Single-Camera-Parallaxe & Spitzen-Heuristik:** Eine einzelne Kamera liefert keine echte 3D-Tiefe. Die Spitze des neuen Darts wird entlang der Kontur-Hauptachse (PCA / `minAreaRect`) über das schmalere Kontur-Ende (Metallspitze vs. breiter Flight) geschätzt. Eng gruppierte Darts oder Draht-Treffer bleiben physikalisch fehleranfällig und werden im UI über den Ein-Klick-Override sofort korrigierbar gemacht.
4. **Bounce-Out, Hand-Filter & Clear-Rückkehr:**
   - Nach `MOTION_DETECTED` wartet die State Machine `settling_ms` (Standard `300 ms`), bis Vibrationen abklingen. Erneute Bewegung während `SETTLING` setzt den Timer zurück.
   - Liegt die neue Konturfläche unter `min_dart_area_px`, gilt das Ereignis als Bounce-Out oder Rauschen und wird verworfen (`SCORING` -> `IDLE`).
   - Überschreitet die geänderte Fläche `hand_area_threshold_px`, gilt dies als Hand beim Ziehen (`SCORING` -> `AWAITING_CLEAR`). Ebenso wechselt die State Machine nach dem 3. Dart, einem Bust oder einem Leg-Finish nach `AWAITING_CLEAR`.
   - Die Rückkehr `AWAITING_CLEAR` -> `IDLE` erfolgt erst, wenn die Differenz gegen `empty_board_ref` mindestens `settling_ms` lang unter `clear_threshold_px` liegt (gleichzeitig wird `empty_board_ref` gegen Lichtdrift aktualisiert).

## 3. 4-Punkt-Kalibrierung (Verbindliche Referenz-Schnittpunkte)

Die 4 Kalibrierpunkte werden manuell auf 4 exakt definierte Drahtgitter-Schnittpunkte am **äußeren Double-Ring** (`r = 170.0 mm`, abgebildet auf `R_OUTER = 250.0 px`) geklickt:

| Punkt | Drahtgitter-Schnittpunkt (äußerer Double-Ring) | Winkel (ab 12 Uhr im Uhrzeigersinn) | Ziel-Koordinate `(x, y)` in `600x600 px` |
| :--- | :--- | :--- | :--- |
| `P1` (oben rechts) | Grenze `20 / 1` | `9.0 Grad` | `(300 + 250 * sin(9°), 300 - 250 * cos(9°))` |
| `P2` (rechts) | Grenze `6 / 10` | `99.0 Grad` | `(300 + 250 * sin(99°), 300 - 250 * cos(99°))` |
| `P3` (unten links) | Grenze `3 / 19` (im Uhrzeigersinn) | `189.0 Grad` | `(300 + 250 * sin(189°), 300 - 250 * cos(189°))` |
| `P4` (links) | Grenze `11 / 14` | `279.0 Grad` | `(300 + 250 * sin(279°), 300 - 250 * cos(279°))` |

> [!NOTE]
> Die 4 Schnittpunkte liegen exakt im 90-Grad-Abstand zueinander (`9°`, `99°`, `189°`, `279°`) und spannen ein maximales Quadrat über dem äußeren Double-Ring auf. Das minimiert die Konditionszahl der Homography-Matrix und reduziert Projektionsfehler am Rand.

## 4. Audio-Caller & Deployment-Grenze

- **0-EUR-Offline-Audio:** Die Sprachausgabe nutzt ausschließlich die Browser-API `window.speechSynthesis` (DE/EN umschaltbar). Vor jedem neuen Wurf ruft das Frontend zwingend `speechSynthesis.cancel()` auf, um Warteschlangen-Staus bei schnellen Würfen auszuschließen.
- **Deployment-Grenze:** Die volle Video-CV-App läuft lokal über Python/FastAPI (`start.ps1` oder Docker). Ein eventuelles späteres GitHub-Pages-Deployment darf niemals ein Python-CV-Backend vortäuschen, sondern würde klar als statisches Offline-Scoreboard abgegrenzt.
- **Arbeitsumgebung:** Alle Tests, Pfade und CI-Skripte sind plattformunabhängig (`pathlib.Path`, `python -m pytest`) ohne fest codierte lokale Windows-Pfade.
