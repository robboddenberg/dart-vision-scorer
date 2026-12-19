(() => {
  "use strict";

  const SEGMENT_ORDER = [
    20, 1, 18, 4, 13, 6, 10, 15, 2, 17,
    3, 19, 7, 16, 8, 11, 14, 9, 12, 5,
  ];
  const CALIBRATION_LABELS = [
    "P1: Grenze 20 / 1",
    "P2: Grenze 6 / 10",
    "P3: Grenze 3 / 19",
    "P4: Grenze 11 / 14",
  ];
  const STATE_LABELS = {
    IDLE: "Bereit",
    MOTION_DETECTED: "Wurf",
    SETTLING: "Beruhigt",
    SCORING: "Auswertung",
    AWAITING_CLEAR: "Board räumen",
  };

  let sessionRevision = 0;
  let calibrationRevision = 0;
  let currentState = null;
  let selectedMultiplier = 1;
  let patchTargetEventId = null;
  let audioEnabled = true;
  let audioLang = "de-DE";
  let setupMode = 501;

  const els = {
    statusPill: document.getElementById("capture-status-pill"),
    audioToggle: document.getElementById("btn-audio-toggle"),
    audioLabel: document.getElementById("audio-label"),
    langToggle: document.getElementById("btn-lang-toggle"),
    langLabel: document.getElementById("lang-label"),
    themeToggle: document.getElementById("btn-theme-toggle"),
    themeLabel: document.getElementById("theme-label"),
    modeBadge: document.getElementById("match-mode-badge"),
    legsBadge: document.getElementById("match-legs-badge"),
    feedback: document.getElementById("match-feedback"),
    playersGrid: document.getElementById("players-grid"),
    activePlayerName: document.getElementById("active-player-name"),
    activeLegLabel: document.getElementById("active-leg-label"),
    heroRemaining: document.getElementById("hero-remaining"),
    checkoutRow: document.getElementById("checkout-row"),
    turnSlots: document.getElementById("turn-slots"),
    padModeTitle: document.getElementById("pad-mode-title"),
    segmentGrid: document.getElementById("segment-grid"),
    calibrationBadge: document.getElementById("calibration-badge"),
    boardRings: document.getElementById("board-rings"),
    boardHitMarkers: document.getElementById("board-hit-markers"),
    setupDialog: document.getElementById("setup-dialog"),
    setupForm: document.getElementById("setup-form"),
    setupPlayerCount: document.getElementById("setup-player-count"),
    setupPlayerNames: document.getElementById("setup-player-names"),
    setupLegFormat: document.getElementById("setup-leg-format"),
    setupLegsTarget: document.getElementById("setup-legs-target"),
    calDialog: document.getElementById("calibration-dialog"),
    calForm: document.getElementById("calibration-form"),
    calPointsGrid: document.getElementById("cal-points-grid"),
  };

  function polarToSvg(rPx, angleDeg) {
    const rad = (angleDeg * Math.PI) / 180;
    return [300 + rPx * Math.sin(rad), 300 - rPx * Math.cos(rad)];
  }

  function renderBoardSvg() {
    const ns = "http://www.w3.org/2000/svg";
    const rings = [250, 238, 157, 145, 23.4, 9.3];
    els.boardRings.textContent = "";

    rings.forEach((r, idx) => {
      const circle = document.createElementNS(ns, "circle");
      circle.setAttribute("cx", "300");
      circle.setAttribute("cy", "300");
      circle.setAttribute("r", String(r));
      circle.setAttribute("fill", idx === 5 ? "#22C55E" : idx === 4 ? "#166534" : "none");
      circle.setAttribute("stroke", "rgba(255,255,255,0.2)");
      circle.setAttribute("stroke-width", "1.2");
      els.boardRings.appendChild(circle);
    });

    SEGMENT_ORDER.forEach((seg, idx) => {
      const borderAngle = idx * 18 - 9;
      const [x1, y1] = polarToSvg(23.4, borderAngle);
      const [x2, y2] = polarToSvg(250, borderAngle);
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", x1.toFixed(1));
      line.setAttribute("y1", y1.toFixed(1));
      line.setAttribute("x2", x2.toFixed(1));
      line.setAttribute("y2", y2.toFixed(1));
      line.setAttribute("stroke", "rgba(255,255,255,0.16)");
      line.setAttribute("stroke-width", "1");
      els.boardRings.appendChild(line);

      const [tx, ty] = polarToSvg(274, idx * 18);
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", tx.toFixed(1));
      txt.setAttribute("y", ty.toFixed(1));
      txt.setAttribute("fill", "#9AA3B2");
      txt.setAttribute("font-size", "16");
      txt.setAttribute("font-weight", "600");
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("dominant-baseline", "central");
      txt.textContent = String(seg);
      els.boardRings.appendChild(txt);
    });
  }

  function renderHitMarkers(state) {
    const ns = "http://www.w3.org/2000/svg";
    els.boardHitMarkers.textContent = "";
    if (!state || !Array.isArray(state.current_turn_darts)) return;

    state.current_turn_darts.forEach((ev) => {
      if (!ev.hit) return;
      const marker = document.createElementNS(ns, "circle");
      marker.setAttribute("cx", String(ev.hit.x));
      marker.setAttribute("cy", String(ev.hit.y));
      marker.setAttribute("r", "6");
      marker.setAttribute("fill", "#3B82F6");
      marker.setAttribute("stroke", "#FFFFFF");
      marker.setAttribute("stroke-width", "2");
      els.boardHitMarkers.appendChild(marker);
    });
  }

  function formatSpokenDart(score) {
    if (!score) return "";
    if (score.multiplier === 0 || score.segment === 0) return "Miss";
    if (score.segment === 25) {
      return score.multiplier === 2 ? "Bullseye" : "Outer Bull";
    }
    const prefix = score.multiplier === 3 ? "Triple" : score.multiplier === 2 ? "Double" : "Single";
    return `${prefix} ${score.segment}`;
  }

  function speakDartAndFollowup(score, state) {
    if (!audioEnabled || typeof window.speechSynthesis === "undefined") return;
    const synth = window.speechSynthesis;
    synth.cancel();

    const firstUtterance = new SpeechSynthesisUtterance(formatSpokenDart(score));
    firstUtterance.lang = audioLang;

    let followText = "";
    if (state.last_event_status === "bust") {
      followText = "Bust";
    } else if (state.last_event_status === "leg_won" || state.last_event_status === "match_won") {
      followText = "Game Shot";
    } else if (state.events && state.events.length > 0 && state.current_turn_darts.length === 0) {
      const lastThree = state.events.slice(-3);
      const total = lastThree.reduce((acc, item) => acc + item.score.points, 0);
      followText = String(total);
    }

    if (followText) {
      firstUtterance.onend = () => {
        const followUtterance = new SpeechSynthesisUtterance(followText);
        followUtterance.lang = audioLang;
        synth.speak(followUtterance);
      };
    }

    synth.speak(firstUtterance);
  }

  async function apiJson(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json();
    if (!res.ok) {
      const detail = typeof data.detail === "string" ? data.detail : data.detail?.message || `HTTP ${res.status}`;
      throw new Error(detail);
    }
    return data;
  }

  function renderMatchState(state) {
    currentState = state;
    const cfg = state.config;
    const formatText = cfg.leg_format === "first_to" ? `First to ${cfg.legs_target}` : `Best of ${cfg.legs_target}`;
    els.modeBadge.textContent = `${cfg.mode} Double-Out`;
    els.legsBadge.textContent = `${formatText} Legs`;

    els.playersGrid.textContent = "";
    const starterIdx = state.current_leg_index % state.players.length;
    state.players.forEach((player, idx) => {
      const card = document.createElement("div");
      card.className = `player-card${idx === state.current_player_index ? " active" : ""}`;

      const top = document.createElement("div");
      top.className = "player-card-top";

      const nameEl = document.createElement("span");
      nameEl.className = "player-name";
      nameEl.textContent = idx === starterIdx ? `${player.name} (Anwurf)` : player.name;

      const legsEl = document.createElement("span");
      legsEl.className = "player-legs";
      legsEl.textContent = `Legs: ${player.legs_won}/${state.legs_to_win}`;

      top.append(nameEl, legsEl);

      const remEl = document.createElement("div");
      remEl.className = "player-rem";
      remEl.textContent = String(player.remaining);

      const avgEl = document.createElement("div");
      avgEl.className = "player-avg";
      avgEl.textContent = `3-Dart-Avg: ${player.three_dart_average.toFixed(1)}`;

      card.append(top, remEl, avgEl);
      els.playersGrid.appendChild(card);
    });

    const activePlayer = state.players[state.current_player_index];
    els.activePlayerName.textContent = activePlayer ? activePlayer.name : "";
    els.activeLegLabel.textContent = `Leg ${state.current_leg_index + 1}`;
    els.heroRemaining.textContent = activePlayer ? String(activePlayer.remaining) : "0";

    els.checkoutRow.textContent = "";
    if (Array.isArray(state.checkout_suggestion) && state.checkout_suggestion.length > 0) {
      state.checkout_suggestion.forEach((step) => {
        const badge = document.createElement("span");
        badge.className = "checkout-badge";
        badge.textContent = step;
        els.checkoutRow.appendChild(badge);
      });
    } else {
      const noneEl = document.createElement("span");
      noneEl.className = "checkout-none";
      noneEl.textContent = state.winner_index !== null
        ? `Match gewonnen: ${state.players[state.winner_index].name}`
        : "Kein direktes Finish";
      els.checkoutRow.appendChild(noneEl);
    }

    els.turnSlots.textContent = "";
    for (let i = 0; i < 3; i += 1) {
      const ev = state.current_turn_darts[i];
      const slotBtn = document.createElement("button");
      slotBtn.type = "button";
      slotBtn.className = `slot-card${ev && ev.event_id === patchTargetEventId ? " selected" : ""}`;
      slotBtn.dataset.testid = `dart-slot-${i + 1}`;

      const lbl = document.createElement("span");
      lbl.className = "slot-label";
      lbl.textContent = ev ? ev.score.label : "--";

      const hint = document.createElement("span");
      hint.className = "slot-hint";
      hint.textContent = ev ? "Klicken zum Korrigieren" : `Dart ${i + 1}`;

      slotBtn.append(lbl, hint);
      if (ev) {
        slotBtn.addEventListener("click", () => {
          patchTargetEventId = patchTargetEventId === ev.event_id ? null : ev.event_id;
          els.padModeTitle.textContent = patchTargetEventId
            ? `Korrektur aktiv (Dart ${i + 1}: ${ev.score.label})`
            : "Manuelle Eingabe";
          renderMatchState(currentState);
        });
      }
      els.turnSlots.appendChild(slotBtn);
    }

    renderHitMarkers(state);
  }

  function updateHealthUi(health) {
    const label = STATE_LABELS[health.capture_state] || health.capture_state;
    els.statusPill.textContent = label;
    els.statusPill.dataset.state = health.capture_state;
    els.calibrationBadge.textContent = health.calibrated ? "Kalibriert" : "Unkalibriert";
  }

  async function submitDart(segment, multiplier) {
    els.feedback.textContent = "";
    try {
      let data;
      if (patchTargetEventId) {
        data = await apiJson(`/api/match/dart/${encodeURIComponent(patchTargetEventId)}`, {
          method: "PATCH",
          body: JSON.stringify({
            if_revision: sessionRevision,
            segment,
            multiplier,
            source: "override",
          }),
        });
        patchTargetEventId = null;
        els.padModeTitle.textContent = "Manuelle Eingabe";
      } else {
        data = await apiJson("/api/match/dart", {
          method: "POST",
          body: JSON.stringify({
            if_revision: sessionRevision,
            segment,
            multiplier,
            source: "manual",
          }),
        });
      }
      sessionRevision = data.meta.revision;
      renderMatchState(data.state);

      const lastEvent = data.state.events[data.state.events.length - 1];
      if (lastEvent) {
        speakDartAndFollowup(lastEvent.score, data.state);
      }
      if (data.state.last_event_status === "bust") {
        els.feedback.textContent = "Bust: Aufnahme zurückgesetzt";
      } else if (data.state.last_event_status === "leg_won") {
        els.feedback.textContent = "Leg gewonnen";
      } else if (data.state.last_event_status === "match_won") {
        els.feedback.textContent = "Match gewonnen";
      }
    } catch (err) {
      els.feedback.textContent = err.message;
    }
  }

  function buildManualPad() {
    els.segmentGrid.textContent = "";
    for (let seg = 1; seg <= 20; seg += 1) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "seg-btn";
      btn.textContent = String(seg);
      btn.dataset.testid = `seg-${seg}`;
      btn.addEventListener("click", () => submitDart(seg, selectedMultiplier));
      els.segmentGrid.appendChild(btn);
    }

    document.querySelectorAll(".mult-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedMultiplier = Number(btn.dataset.mult);
        document.querySelectorAll(".mult-btn").forEach((other) => {
          other.classList.toggle("active", other === btn);
        });
      });
    });

    document.querySelectorAll("[data-special]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = Number(btn.dataset.special);
        if (val === 50) submitDart(25, 2);
        else if (val === 25) submitDart(25, 1);
        else submitDart(0, 0);
      });
    });
  }

  function renderSetupPlayerInputs() {
    const count = Number(els.setupPlayerCount.value);
    els.setupPlayerNames.textContent = "";
    for (let i = 1; i <= count; i += 1) {
      const input = document.createElement("input");
      input.type = "text";
      input.className = "input-field";
      input.value = `Spieler ${i}`;
      input.required = true;
      input.maxLength = 24;
      input.dataset.playerInput = String(i);
      els.setupPlayerNames.appendChild(input);
    }
  }

  function renderCalibrationInputs(points) {
    els.calPointsGrid.textContent = "";
    CALIBRATION_LABELS.forEach((label, idx) => {
      const pt = points[idx] || { x: 300, y: 300 };
      const wrapper = document.createElement("div");
      wrapper.className = "form-row";
      const lbl = document.createElement("label");
      lbl.textContent = label;
      const row = document.createElement("div");
      row.className = "legs-controls";

      const xIn = document.createElement("input");
      xIn.type = "number";
      xIn.step = "0.1";
      xIn.className = "input-field";
      xIn.value = String(pt.x);
      xIn.dataset.calX = String(idx);

      const yIn = document.createElement("input");
      yIn.type = "number";
      yIn.step = "0.1";
      yIn.className = "input-field";
      yIn.value = String(pt.y);
      yIn.dataset.calY = String(idx);

      row.append(xIn, yIn);
      wrapper.append(lbl, row);
      els.calPointsGrid.appendChild(wrapper);
    });
  }

  function defaultCanonicalPoints() {
    return [9, 99, 189, 279].map((deg) => {
      const [x, y] = polarToSvg(250, deg);
      return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)) };
    });
  }

  function bindEvents() {
    els.audioToggle.addEventListener("click", () => {
      audioEnabled = !audioEnabled;
      els.audioToggle.setAttribute("aria-pressed", String(audioEnabled));
      els.audioLabel.textContent = audioEnabled ? "Audio an" : "Audio aus";
    });

    els.langToggle.addEventListener("click", () => {
      audioLang = audioLang === "de-DE" ? "en-US" : "de-DE";
      els.langLabel.textContent = audioLang === "de-DE" ? "DE" : "EN";
    });

    els.themeToggle.addEventListener("click", () => {
      const html = document.documentElement;
      const next = html.dataset.theme === "dark" ? "light" : "dark";
      html.dataset.theme = next;
      els.themeLabel.textContent = next === "dark" ? "Nacht" : "Tag";
    });

    document.getElementById("btn-undo").addEventListener("click", async () => {
      try {
        const data = await apiJson("/api/match/undo", {
          method: "POST",
          body: JSON.stringify({ if_revision: sessionRevision }),
        });
        sessionRevision = data.meta.revision;
        renderMatchState(data.state);
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-miss").addEventListener("click", () => submitDart(0, 0));

    document.getElementById("btn-next-turn").addEventListener("click", async () => {
      try {
        const data = await apiJson("/api/match/next-turn", {
          method: "POST",
          body: JSON.stringify({ if_revision: sessionRevision }),
        });
        sessionRevision = data.meta.revision;
        renderMatchState(data.state);
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-recalibrate-ref").addEventListener("click", async () => {
      try {
        await apiJson("/api/capture/recalibrate-ref", { method: "POST" });
        els.feedback.textContent = "Leere Board-Referenz aktualisiert";
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-open-setup").addEventListener("click", () => {
      renderSetupPlayerInputs();
      els.setupDialog.showModal();
    });
    document.getElementById("btn-close-setup").addEventListener("click", () => els.setupDialog.close());
    document.getElementById("btn-cancel-setup").addEventListener("click", () => els.setupDialog.close());
    els.setupPlayerCount.addEventListener("change", renderSetupPlayerInputs);

    document.querySelectorAll("#setup-mode-group .seg-opt").forEach((btn) => {
      btn.addEventListener("click", () => {
        setupMode = Number(btn.dataset.mode);
        document.querySelectorAll("#setup-mode-group .seg-opt").forEach((other) => {
          other.classList.toggle("active", other === btn);
        });
      });
    });

    els.setupForm.addEventListener("submit", async (evt) => {
      evt.preventDefault();
      const players = Array.from(els.setupPlayerNames.querySelectorAll("input"))
        .map((inp) => inp.value.trim())
        .filter(Boolean);
      try {
        const data = await apiJson("/api/match", {
          method: "POST",
          body: JSON.stringify({
            if_revision: sessionRevision,
            mode: setupMode,
            leg_format: els.setupLegFormat.value,
            legs_target: Number(els.setupLegsTarget.value),
            players,
          }),
        });
        sessionRevision = data.meta.revision;
        renderMatchState(data.state);
        els.setupDialog.close();
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-open-calibration").addEventListener("click", async () => {
      try {
        const cal = await apiJson("/api/calibration");
        calibrationRevision = cal.meta?.revision || 0;
        const pts = cal.data?.source_points || defaultCanonicalPoints();
        renderCalibrationInputs(pts);
        els.calDialog.showModal();
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-close-calibration").addEventListener("click", () => els.calDialog.close());
    document.getElementById("btn-cal-defaults").addEventListener("click", () => {
      renderCalibrationInputs(defaultCanonicalPoints());
    });

    els.calForm.addEventListener("submit", async (evt) => {
      evt.preventDefault();
      const pts = [0, 1, 2, 3].map((idx) => ({
        x: Number(els.calPointsGrid.querySelector(`[data-cal-x="${idx}"]`).value),
        y: Number(els.calPointsGrid.querySelector(`[data-cal-y="${idx}"]`).value),
      }));
      try {
        const res = await apiJson("/api/calibration", {
          method: "PUT",
          body: JSON.stringify({
            if_revision: calibrationRevision,
            source_points: pts,
          }),
        });
        calibrationRevision = res.meta.revision;
        els.calibrationBadge.textContent = "Kalibriert";
        els.calDialog.close();
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.addEventListener("keydown", (evt) => {
      const tag = document.activeElement?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if (evt.key === "Escape") {
          els.setupDialog.close();
          els.calDialog.close();
        }
        return;
      }
      if (evt.key === "z" || evt.key === "Z") {
        document.getElementById("btn-undo").click();
      } else if (evt.key === "m" || evt.key === "M") {
        document.getElementById("btn-miss").click();
      } else if (evt.code === "Space") {
        evt.preventDefault();
        document.getElementById("btn-next-turn").click();
      } else if (evt.key === "Escape") {
        patchTargetEventId = null;
        els.padModeTitle.textContent = "Manuelle Eingabe";
        els.setupDialog.close();
        els.calDialog.close();
      }
    });
  }

  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/live`);
    ws.addEventListener("message", (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "state" && msg.payload) {
          updateHealthUi(msg.payload);
        } else if (msg.type === "match" && msg.payload?.state) {
          sessionRevision = msg.payload.meta?.revision ?? sessionRevision;
          renderMatchState(msg.payload.state);
        } else if (msg.type === "hit" && msg.payload?.score && currentState) {
          speakDartAndFollowup(msg.payload.score, currentState);
        }
      } catch {
        // Ignoriere ungueltige WS-Frames
      }
    });
  }

  async function init() {
    renderBoardSvg();
    buildManualPad();
    bindEvents();

    const [health, match] = await Promise.all([
      apiJson("/api/health"),
      apiJson("/api/match"),
    ]);
    updateHealthUi(health);
    sessionRevision = match.meta?.revision || 0;
    renderMatchState(match.state);
    connectWebSocket();
  }

  init().catch((err) => {
    els.feedback.textContent = err.message;
  });
})();
