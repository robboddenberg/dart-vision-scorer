# dart-vision-scorer

Lokale Steeldart-Vision-Web-App (MVP Rev. 4.1) zur automatischen Punktezählung per Webcam oder MJPEG-Stream mit 4-Punkt-Homography, deterministischem WDF-Polar-Mapping, 501/301 Double-Out-Turnier-Engine, sofortiger Einzelwurf-Sprachausgabe, dynamischem Checkout-Guide und Obsidian Anti-Slop-UI.

## Status

Phase 0 (Architektur, Canvas-Dokumentation, Leitplanken und `task.json`-Abnahmevertrag) ist abgeschlossen. Details zu Umfang, Leitplanken und nächstem Schritt stehen in:

- [AGENTS.md](./AGENTS.md)
- [docs/CONSTRAINTS.md](./docs/CONSTRAINTS.md)
- [docs/FEATURE-INVENTAR.md](./docs/FEATURE-INVENTAR.md)
- [docs/ANNAHMEN.md](./docs/ANNAHMEN.md)
- [docs/DESIGN.md](./docs/DESIGN.md)
- [docs/SESSION-STATE.md](./docs/SESSION-STATE.md)

## Betriebsmodus (Deployment-Grenze)

Die vollständige Computer-Vision-App läuft lokal über Python/FastAPI (Standard-Bindung `127.0.0.1`). Die finale Start-, Docker- und CI-Dokumentation wird in Phase 3 ergänzt.
