---
titel: Verbindlicher UI/UX-Design-Vertrag (Obsidian Anti-Slop)
projekt: dart-vision-scorer
stand: 2026-12-19
status: verbindlich
tags:
  - design
  - anti-slop
  - accessibility
  - frontend
---

# docs/DESIGN.md: Obsidian Anti-Slop UI-Vertrag

Dieser Design-Vertrag ist verbindlich vor dem ersten Frontend-Code. Ziel ist ein ruhiges, kontrastreiches Turnier-Interface, dessen Kerndaten (Restscore, Checkout-Weg, aktive Aufnahme) aus **2,37 m Abstand am Oche** auf einen Blick lesbar sind.

## 1. Farb- & Surface-System (CSS Custom Properties)

### Obsidian Dark Mode (Standard)

| Token | Wert | Einsatz |
| :--- | :--- | :--- |
| `--bg-app` | `#0B0D11` | Globaler Seitenhintergrund (tiefes Obsidian statt Reinschwarz) |
| `--bg-surface` | `#12151C` | Primäre Panels und Spieler-Karten |
| `--bg-elevated` | `#181C26` | Aktive Steuerungselemente, Hover-Zustände, Modals |
| `--border-hairline` | `rgba(255, 255, 255, 0.08)` | Feine `1px` Trennlinien statt Schattenkaskaden |
| `--text-primary` | `#F3F5F9` | Restscore, Überschriften, aktive Werte |
| `--text-secondary` | `#9AA3B2` | Labels, Averages, sekundäre Infos |
| `--accent-primary` | `#3B82F6` | Aktiver Spieler-Indikator, primäre Aktionen, Fokus-Ring |
| `--status-ok` | `#22C55E` | Checkout-Signal, stabile Kalibrierung, Double-Treffer (nur Text/Pill/Akzent) |
| `--status-warn` | `#F59E0B` | `SETTLING` / `AWAITING_CLEAR`, Korrektur-Hinweis (nur Text/Pill/Akzent) |
| `--status-danger` | `#EF4444` | Bust, Kamera-Verlust, Konfliktmeldung (nur Text/Pill/Akzent) |

### Optionaler Light Mode (Toggle in Top-Bar)

| Token | Wert | Einsatz |
| :--- | :--- | :--- |
| `--bg-app` | `#F7F8FA` | Kühles Papierweiß |
| `--bg-surface` | `#FFFFFF` | Panels mit feiner Hairline |
| `--bg-elevated` | `#EEF2F6` | Aktive Controls, Hover-Zustände, Modals |
| `--border-hairline` | `#E2E8F0` | `1px` Trennlinien ohne Schattenkaskaden |
| `--text-primary` | `#0F172A` | Hoher Kontrast für Zahlen & Labels |
| `--text-secondary` | `#475569` | Sekundäre Metadaten & Averages |

## 2. Typografie, Radien & Lesbarkeit aus 2,37 m

- **Schriften:** Geometrische Sans für Display/Score (*Plus Jakarta Sans* / System-UI Fallback), *Inter* für UI-Texte.
- **Zahlen-Disziplin:** Globales `font-variant-numeric: tabular-nums` auf Restscore, Dart-Werten, Checkout-Badges, Leg-Zählern und 3-Dart-Averages.
- **2,37-m-Hierarchie:**
  - Aktiver Restscore: `clamp(4.5rem, 9vw, 7.5rem)`, Gewicht `700`, `line-height: 1`.
  - Dynamische Checkout-Badges direkt unter dem Restscore (z. B. `T20` `T20` `D20`): `clamp(1.25rem, 2.5vw, 1.75rem)`, klar getrennte Pill-Badges, live angepasst an 3, 2 oder 1 verbleibende Darts.
  - Aktuelle 3-Dart-Aufnahme: 3 gleich große Slots mit direktem Ein-Klick-Korrektur-Trigger je Dart.
- **Radien:** `8px` bis `10px` für Buttons, Badges und Inputs; `12px` bis `16px` für Panels und Cards.

## 3. Strikte Anti-Slop-Verbote

> [!WARNING]
> Jede Verletzung dieser Verbote führt im Verifier-Gate zur Ablehnung (`[rejected]`).

- **Kein Purple-to-Indigo-Gradient** auf Hintergründen, Cards oder Buttons.
- **Kein Card-in-Card-Nesting** mit schweren Drop-Shadows (Flächentrennung ausschließlich über `1px` Hairlines und sanfte Surface-Abstufung).
- **Keine dekorativen "Icon-in-a-rounded-square"-Füller** ohne Funktion.
- **100 % Verbot von System-Emojis** als UI-Icons. Ausschließlich einheitliche `1.75px` Stroke-SVGs im Lucide-Stil.
- **Keine Gedankenstriche** (En-Dash oder Em-Dash) in deutschen UI-Texten; ausschließlich `du`-Form mit echten Umlauten (`ä, ö, ü, ß`).
- **Keine Entwickler-Regel-Banner** oder Debug-Textwände im produktiven Layout.

## 4. Layout-Zonen & Bedienfluss

1. **Kompakte Top-Bar (`56px`):** App-Titel, Kamera-/State-Machine-Statuspille (`Bereit`, `Wurf`, `Beruhigt`, `Board räumen`), Audio-Caller-Toggle (Stumm / aktiv + `DE`/`EN`), Light/Dark-Toggle, Button `Neues Match`, Button `Kalibrieren`.
2. **Asymmetrischer Editorial-Split (Desktop 2-spaltig, Mobile gestapelt):**
   - **Links (Scoreboard & Fokus aus 2,37 m):** Spieler-Karten (1 bis 4 Spieler, aktiver Spieler mit dezentem linken Akzentbalken und Anwurf-Markierung), riesiger Restscore, dynamische Checkout-Badges, 3 einzelne Dart-Slots der laufenden Aufnahme mit Ein-Klick-Korrektur, Leg-Stand (`First to X` / `Best of X`) und 3-Dart-Average.
   - **Rechts (Live-Vision & schneller Eingriff):** Live-Board-Overlay (entzerrte 600x600-Vorschau mit markierter Trefferspitze oder 4-Punkt-Kalibrier-Overlay), kompakte Schnell-Aktionsleiste (`Undo`, `Miss`, `Nächster Spieler`, `Re-Kalibrieren`) sowie umschaltbarer manueller Eingabe-Modus (Segment-Matrix `1..20`, `Single`/`Double`/`Triple`, `25`, `Bull`, `Miss`) als vollständiger Fallback ohne Kamera.
3. **Schlankes Match-Setup-Dialog (`<dialog>`):** Auswahl `501` oder `301`, Modus `First to` / `Best of` mit Schnellwahl (`1`, `3`, `5`) plus freier Zahlen-Eingabe, Spieleranzahl (`1` bis `4`) und Namen.

## 5. Audio-Caller, A11y & Tastatur-Shortcuts

- **Sofortige Einzelwurf-Ansage (`window.speechSynthesis`):**
  - Nach jedem Dart sofortiges `window.speechSynthesis.cancel()` gefolgt von klarer Ansage (z. B. `"Double 20"`, `"Triple 19"`, `"Single 5"`, `"Bullseye"`, `"Outer Bull"`, `"Miss"`).
  - Nach Dart 3 (oder bei Bust / Leg-Gewinn) wird die Aufnahme-Ansage (`"100"`, `"Bust"`, `"Game Shot"`) über `utterance.onend` an die Einzelwurf-Ansage angehängt, sodass `cancel()` den vorherigen Wurf nicht abschneidet und dennoch kein Sprachstau über mehrere Würfe entsteht.
- **Barrierefreiheit & Test-Seams:** Alle interaktiven Elemente mindestens `44px x 44px` Touch-Fläche, sichtbare `:focus-visible`-Ringe, echtes `<dialog>` für Setup/Korrektur, `aria-live="polite"` für Treffer-Status sowie stabile `data-testid`-Anker an Restscore, Checkout-Badges, Dart-Slots und Override-Buttons.
- **Tastatur-Shortcuts (automatisch deaktiviert bei Fokus in `<input>`, `<textarea>`, `<select>` oder `[contenteditable]`):**
  - `Z`: Undo letzter Dart
  - `M`: Miss (0 Punkte) verbuchen
  - `Space`: Nächster Spieler / Aufnahme abschließen
  - `Escape`: Aktives Modal/Korrektur-Popover schließen
- **Pflicht-Gate:** Nach der Frontend-Umsetzung wird die laufende App visuell per Browser-Check / Screenshot gegen diesen Vertrag abgenommen.

## 6. Mobile-Dreifuß-Modus & Standalone-PWA (Phase 4)

- **Mobile-First Tabs (`<= 960px`, Touch-Ziele `>= 44px`):** Fixe Bottom-Navigation mit 3 klaren Ansichten:
  1. **`Oche` (Standard im Spiel):** Voller Bildschirm für Restscore, Checkout-Badges, 3 Dart-Slots und `Undo`/`Miss`/`Nächster`. Das aktive `<video>` bleibt dabei gerendert (`position: fixed; width: 1px; height: 1px; opacity: 0.01; pointer-events: none; z-index: -1;`), niemals `display: none`, damit iOS Safari den Video-Stream nicht einfriert.
  2. **`Kamera`:** Live-Rückkamera-Vorschau (`<video playsinline muted autoplay>`) mit Start/Stopp-Button, 4-Punkt-Tap-Kalibrierung direkt auf dem Kamerabild (`touch-action: none`, exaktes `clientToVideoCoords()`-Mapping, 3x-Zoom-Lupe), Referenz-Reset (`Leeres Board merken`) und Live-Statuspille.
  3. **`Eingabe`:** Manuelle Segment-Matrix (`1..20`, `Single`/`Double`/`Triple`, `25`, `Bull`, `Miss`) und Ein-Klick-Korrektur.
- **PWA-Installation (iOS & Android):** `manifest.json` (`display: "standalone"`, `theme_color: "#0B0D11"`, `background_color: "#0B0D11"`, Relative-Start-URL `./`) und Offline-Service-Worker `sw.js`.
- **Relative Asset-Pfade:** Alle `<link>`, `<script>` und `fetch()`-Aufrufe nutzen `./`-Pfade, damit die App sowohl lokal (`127.0.0.1:8000`) als auch unter `https://robboddenberg.github.io/dart-vision-scorer/` ohne 404 lädt.
