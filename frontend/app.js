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

  const STORAGE_MATCH_KEY = "dart_vision_match_archive_v1";
  const STORAGE_CAL_KEY = "dart_vision_calibration_v1";

  let backendMode = false;
  let sessionRevision = 0;
  let calibrationRevision = 0;
  let currentState = null;
  let selectedMultiplier = 1;
  let patchTargetEventId = null;
  let audioEnabled = true;
  let audioLang = "de-DE";
  let audioUnlocked = false;
  let setupMode = 501;

  let browserEngine = null;
  let checkoutGuide = null;

  // Browser-Kamera & Vision-Pipeline (Standalone-Dreifuss-Modus)
  let cameraStream = null;
  let cameraActive = false;
  let cameraRafId = null;
  let wakeLock = null;
  let tapCalibrationPoints = [];
  let tapCalibrating = false;
  let warpLut = null;
  let emptyBoardLuma = null;
  let prevDartLuma = null;
  let prevFrameLuma = null;
  let lastLutDims = { width: 0, height: 0 };
  let lastAnalysisMs = 0;
  let lastRenderedStatus = "";
  const VISION_INTERVAL_MS = 160;

  const captureSm = new window.DartVision.BrowserCaptureStateMachine({
    settlingMs: 300,
    motionThresholdPx: 100.0,
    minDartAreaPx: 120.0,
    handAreaThresholdPx: 18000.0,
    clearThresholdPx: 80.0,
  });

  const scratchCanvas = document.createElement("canvas");
  const scratchCtx = scratchCanvas.getContext("2d", { willReadFrequently: true });

  const els = {
    statusPill: document.getElementById("capture-status-pill"),
    modeSourceBadge: document.getElementById("mode-source-badge"),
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
    cameraVideo: document.getElementById("camera-video"),
    cameraOverlay: document.getElementById("camera-overlay-canvas"),
    loupeCanvas: document.getElementById("loupe-canvas"),
    cameraToggle: document.getElementById("btn-camera-toggle"),
    applyPresetCalBtn: document.getElementById("btn-apply-preset-cal"),
    tapCalibrateBtn: document.getElementById("btn-tap-calibrate"),
    cameraHint: document.getElementById("camera-hint"),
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

  function unlockIosAudio() {
    if (audioUnlocked || typeof window.speechSynthesis === "undefined") return;
    try {
      const primer = new SpeechSynthesisUtterance(" ");
      primer.volume = 0;
      window.speechSynthesis.speak(primer);
      audioUnlocked = true;
    } catch {
      // Ignorieren, falls Browser SpeechSynthesis blockiert
    }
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
      let spokenFollow = false;
      const speakFollow = () => {
        if (spokenFollow) return;
        spokenFollow = true;
        const followUtterance = new SpeechSynthesisUtterance(followText);
        followUtterance.lang = audioLang;
        synth.speak(followUtterance);
      };
      firstUtterance.onend = speakFollow;
      window.setTimeout(speakFollow, 1400);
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

  function saveStandaloneArchive() {
    if (!browserEngine) return;
    try {
      window.localStorage.setItem(STORAGE_MATCH_KEY, JSON.stringify(browserEngine.toArchive()));
    } catch {
      // Speicher voll oder privat
    }
  }

  function saveStandaloneCalibration(points) {
    try {
      window.localStorage.setItem(STORAGE_CAL_KEY, JSON.stringify(points));
    } catch {
      // Ignorieren
    }
  }

  function loadStandaloneCalibration() {
    try {
      const raw = window.localStorage.getItem(STORAGE_CAL_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) && parsed.length === 4 ? parsed : null;
    } catch {
      return null;
    }
  }

  function scoreFromInput(segment, multiplier, source = "manual") {
    if (multiplier === 0 || segment === 0) {
      return { segment: 0, multiplier: 0, points: 0, label: "Miss", source };
    }
    if (segment === 25) {
      return {
        segment: 25,
        multiplier,
        points: 25 * multiplier,
        label: multiplier === 2 ? "Bull" : "25",
        source,
      };
    }
    const prefix = multiplier === 3 ? "T" : multiplier === 2 ? "D" : "S";
    return {
      segment,
      multiplier,
      points: segment * multiplier,
      label: `${prefix}${segment}`,
      source,
    };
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

  function updateStatusPill(stateValue, isCalibrated = null) {
    if (stateValue && stateValue !== lastRenderedStatus) {
      lastRenderedStatus = stateValue;
      const label = STATE_LABELS[stateValue] || stateValue;
      els.statusPill.textContent = label;
      els.statusPill.dataset.state = stateValue;
    }
    if (isCalibrated !== null) {
      els.calibrationBadge.textContent = isCalibrated ? "Kalibriert" : "Unkalibriert";
    }
  }

  function applyFeedbackStatus(state) {
    if (state.last_event_status === "bust") {
      els.feedback.textContent = "Bust: Aufnahme zurückgesetzt";
    } else if (state.last_event_status === "leg_won") {
      els.feedback.textContent = "Leg gewonnen";
    } else if (state.last_event_status === "match_won") {
      els.feedback.textContent = "Match gewonnen";
    }
  }

  async function submitDart(segment, multiplier, source = "manual", hit = null) {
    unlockIosAudio();
    els.feedback.textContent = "";
    try {
      let nextState;
      if (backendMode) {
        let data;
        if (patchTargetEventId) {
          data = await apiJson(`./api/match/dart/${encodeURIComponent(patchTargetEventId)}`, {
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
          data = await apiJson("./api/match/dart", {
            method: "POST",
            body: JSON.stringify({
              if_revision: sessionRevision,
              segment,
              multiplier,
              source,
            }),
          });
        }
        sessionRevision = data.meta.revision;
        nextState = data.state;
      } else {
        if (patchTargetEventId) {
          nextState = browserEngine.patchDart(
            patchTargetEventId,
            scoreFromInput(segment, multiplier, "override")
          );
          patchTargetEventId = null;
          els.padModeTitle.textContent = "Manuelle Eingabe";
        } else {
          nextState = browserEngine.recordDart(
            scoreFromInput(segment, multiplier, source),
            hit
          );
        }
        saveStandaloneArchive();
      }

      renderMatchState(nextState);
      const lastEvent = nextState.events[nextState.events.length - 1];
      if (lastEvent) {
        speakDartAndFollowup(lastEvent.score, nextState);
      }
      applyFeedbackStatus(nextState);
      return nextState;
    } catch (err) {
      els.feedback.textContent = err.message;
      return null;
    }
  }

  function getVideoRenderBox() {
    const video = els.cameraVideo;
    const rect = video.getBoundingClientRect();
    const vw = video.videoWidth || rect.width;
    const vh = video.videoHeight || rect.height;
    if (!rect.width || !rect.height || !vw || !vh) {
      return null;
    }

    const videoRatio = vw / vh;
    const boxRatio = rect.width / rect.height;
    let renderW = rect.width;
    let renderH = rect.height;
    let offsetX = 0;
    let offsetY = 0;

    if (boxRatio > videoRatio) {
      renderW = rect.height * videoRatio;
      offsetX = (rect.width - renderW) / 2;
    } else {
      renderH = rect.width / videoRatio;
      offsetY = (rect.height - renderH) / 2;
    }

    return { rect, vw, vh, renderW, renderH, offsetX, offsetY };
  }

  function clientToVideoCoords(clientX, clientY) {
    const box = getVideoRenderBox();
    if (!box) {
      return { x: 0, y: 0 };
    }
    const relX = Math.min(Math.max(clientX - box.rect.left - box.offsetX, 0), box.renderW);
    const relY = Math.min(Math.max(clientY - box.rect.top - box.offsetY, 0), box.renderH);
    return {
      x: (relX / box.renderW) * box.vw,
      y: (relY / box.renderH) * box.vh,
    };
  }

  function drawCalibrationOverlay() {
    const canvas = els.cameraOverlay;
    const box = getVideoRenderBox();
    if (!box) return;

    const targetW = Math.round(box.rect.width);
    const targetH = Math.round(box.rect.height);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Falls 4 Punkte gesetzt sind, feines Verbindungsquadrat zur sofortigen Sichtkontrolle zeichnen
    if (tapCalibrationPoints.length === 4) {
      ctx.beginPath();
      tapCalibrationPoints.forEach((pt, idx) => {
        const cx = box.offsetX + (pt.x / box.vw) * box.renderW;
        const cy = box.offsetY + (pt.y / box.vh) * box.renderH;
        if (idx === 0) ctx.moveTo(cx, cy);
        else ctx.lineTo(cx, cy);
      });
      ctx.closePath();
      ctx.strokeStyle = "rgba(59, 130, 246, 0.55)";
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }

    tapCalibrationPoints.forEach((pt, idx) => {
      const cx = box.offsetX + (pt.x / box.vw) * box.renderW;
      const cy = box.offsetY + (pt.y / box.vh) * box.renderH;
      ctx.beginPath();
      ctx.arc(cx, cy, 8, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(59, 130, 246, 0.85)";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#ffffff";
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.font = "600 12px Inter, sans-serif";
      ctx.fillText(String(idx + 1), cx + 12, cy + 4);
    });
  }

  function drawLoupe(videoX, videoY) {
    const video = els.cameraVideo;
    if (!video.videoWidth || !video.videoHeight) return;
    const loupe = els.loupeCanvas;
    loupe.classList.remove("hidden");
    const ctx = loupe.getContext("2d");
    if (!ctx) return;

    const patchSize = 40;
    const sx = Math.max(0, Math.min(video.videoWidth - patchSize, videoX - patchSize / 2));
    const sy = Math.max(0, Math.min(video.videoHeight - patchSize, videoY - patchSize / 2));
    ctx.clearRect(0, 0, loupe.width, loupe.height);
    ctx.drawImage(video, sx, sy, patchSize, patchSize, 0, 0, loupe.width, loupe.height);

    ctx.strokeStyle = "#3B82F6";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(loupe.width / 2, 0);
    ctx.lineTo(loupe.width / 2, loupe.height);
    ctx.moveTo(0, loupe.height / 2);
    ctx.lineTo(loupe.width, loupe.height / 2);
    ctx.stroke();
  }

  function applyBrowserCalibration(points) {
    const video = els.cameraVideo;
    const vw = video.videoWidth || 640;
    const vh = video.videoHeight || 480;
    warpLut = window.DartVision.buildWarpLut(points, vw, vh);
    lastLutDims = { width: vw, height: vh };
    emptyBoardLuma = null;
    prevDartLuma = null;
    prevFrameLuma = null;
    captureSm.reset();
    saveStandaloneCalibration(points);
    updateStatusPill("IDLE", true);
    drawCalibrationOverlay();
  }

  async function requestWakeLock() {
    if (!("wakeLock" in navigator)) return;
    try {
      wakeLock = await navigator.wakeLock.request("screen");
    } catch {
      // WakeLock nicht unterstuetzt oder Akku-Sparmodus
    }
  }

  function processCameraLoop(nowMs) {
    if (!cameraActive) return;
    cameraRafId = window.requestAnimationFrame(processCameraLoop);

    // Waehrend der Kalibrierung oder innerhalb des Throttle-Fensters keine CPU-lastige Analyse
    if (tapCalibrating || els.calDialog.open) return;
    if (nowMs - lastAnalysisMs < VISION_INTERVAL_MS) return;
    lastAnalysisMs = nowMs;

    const video = els.cameraVideo;
    if (video.readyState >= 2 && video.videoWidth > 0 && video.videoHeight > 0 && warpLut) {
      if (lastLutDims.width !== video.videoWidth || lastLutDims.height !== video.videoHeight) {
        if (tapCalibrationPoints.length === 4) {
          applyBrowserCalibration(tapCalibrationPoints);
        }
      }

      if (scratchCanvas.width !== video.videoWidth || scratchCanvas.height !== video.videoHeight) {
        scratchCanvas.width = video.videoWidth;
        scratchCanvas.height = video.videoHeight;
      }

      scratchCtx.drawImage(video, 0, 0, video.videoWidth, video.videoHeight);
      const rgba = scratchCtx.getImageData(0, 0, video.videoWidth, video.videoHeight).data;
      const warpedLuma = window.DartVision.warpToLuma(rgba, warpLut);

      if (!emptyBoardLuma) {
        emptyBoardLuma = warpedLuma;
        prevDartLuma = warpedLuma;
        prevFrameLuma = warpedLuma;
      } else {
        const motion = window.DartVision.countDiffAndMask(prevFrameLuma, warpedLuma);
        prevFrameLuma = warpedLuma;
        const diffEmpty = window.DartVision.countDiffAndMask(emptyBoardLuma, warpedLuma);
        const diffDart = window.DartVision.countDiffAndMask(prevDartLuma, warpedLuma);
        const dartCount = currentState ? currentState.current_turn_darts.length : 0;

        const transition = captureSm.step(
          motion.count,
          diffDart.count,
          diffEmpty.count,
          Date.now(),
          dartCount
        );
        updateStatusPill(transition.state);

        if (transition.action === "score_dart") {
          const hits = window.DartVision.detectDartTipFromMask(diffDart.mask, 600, 600, 120);
          if (hits.length > 0) {
            const hit = hits[0];
            const score = window.DartVision.pointToScore(hit.x, hit.y, "vision");
            prevDartLuma = warpedLuma;
            submitDart(score.segment, score.multiplier, "vision", hit).then((nextState) => {
              if (
                nextState &&
                (nextState.last_event_status === "bust" ||
                  nextState.last_event_status === "leg_won" ||
                  nextState.last_event_status === "match_won")
              ) {
                captureSm.forceAwaitingClear();
                updateStatusPill("AWAITING_CLEAR");
              }
            });
          }
        } else if (transition.action === "board_cleared") {
          emptyBoardLuma = warpedLuma;
          prevDartLuma = warpedLuma;
        }
      }
    }
  }

  async function toggleCamera() {
    unlockIosAudio();
    if (cameraActive) {
      cameraActive = false;
      if (cameraRafId !== null) window.cancelAnimationFrame(cameraRafId);
      if (cameraStream) {
        cameraStream.getTracks().forEach((t) => t.stop());
      }
      cameraStream = null;
      els.cameraToggle.textContent = "Kamera starten";
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      els.feedback.textContent = "Kamera-API im Browser nicht verfügbar.";
      return;
    }

    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 960 },
          height: { ideal: 1280 },
        },
      });
      els.cameraVideo.srcObject = cameraStream;
      await els.cameraVideo.play();
      cameraActive = true;
      lastAnalysisMs = 0;
      els.cameraToggle.textContent = "Kamera stoppen";
      await requestWakeLock();

      const savedPts = loadStandaloneCalibration();
      if (savedPts) {
        tapCalibrationPoints = savedPts;
      } else {
        tapCalibrationPoints = defaultCanonicalPoints();
      }
      applyBrowserCalibration(tapCalibrationPoints);

      cameraRafId = window.requestAnimationFrame(processCameraLoop);
    } catch (err) {
      els.feedback.textContent = `Kamera-Start fehlgeschlagen: ${err.message}`;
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
    const vw = els.cameraVideo.videoWidth || 1392;
    const vh = els.cameraVideo.videoHeight || 1855;
    return window.DartVision.defaultCameraCalibrationPoints(vw, vh);
  }

  function bindEvents() {
    const onGlobalTouch = () => captureSm.suppressTouch(Date.now(), 1200);
    window.addEventListener("pointerdown", onGlobalTouch, { capture: true, passive: true });
    window.addEventListener("touchstart", onGlobalTouch, { capture: true, passive: true });

    document.addEventListener("visibilitychange", async () => {
      if (document.visibilityState === "visible" && cameraActive) {
        if (els.cameraVideo.paused) {
          els.cameraVideo.play().catch(() => {});
        }
        await requestWakeLock();
      }
    });

    document.querySelectorAll(".mobile-nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.dataset.tab;
        document.body.dataset.mobileTab = tab;
        document.querySelectorAll(".mobile-nav-btn").forEach((other) => {
          other.classList.toggle("active", other === btn);
        });
        if (tab === "kamera") {
          drawCalibrationOverlay();
        }
      });
    });

    els.cameraToggle.addEventListener("click", toggleCamera);

    els.applyPresetCalBtn.addEventListener("click", async () => {
      tapCalibrating = false;
      els.loupeCanvas.classList.add("hidden");
      tapCalibrationPoints = defaultCanonicalPoints();
      applyBrowserCalibration(tapCalibrationPoints);
      if (backendMode) {
        try {
          const res = await apiJson("./api/calibration", {
            method: "PUT",
            body: JSON.stringify({
              if_revision: calibrationRevision,
              source_points: tapCalibrationPoints,
            }),
          });
          calibrationRevision = res.meta.revision;
        } catch (err) {
          els.feedback.textContent = err.message;
        }
      }
      els.cameraHint.textContent = "Vermessene Standard-Kalibrierung aktiv (P1 20/1, P2 6/10, P3 3/19, P4 11/14).";
    });

    els.tapCalibrateBtn.addEventListener("click", () => {
      tapCalibrating = true;
      tapCalibrationPoints = [];
      drawCalibrationOverlay();
      els.cameraHint.textContent = "Punkt 1/4: Ziehe das Fadenkreuz auf 20 / 1 am äußeren Double-Ring und lasse los.";
    });

    let pointerAiming = false;

    els.cameraOverlay.addEventListener("pointerdown", (evt) => {
      if (!tapCalibrating) return;
      pointerAiming = true;
      if (els.cameraOverlay.setPointerCapture) {
        try {
          els.cameraOverlay.setPointerCapture(evt.pointerId);
        } catch {
          // Ignorieren falls synthetisches Event
        }
      }
      const pt = clientToVideoCoords(evt.clientX, evt.clientY);
      drawLoupe(pt.x, pt.y);
    });

    els.cameraOverlay.addEventListener("pointermove", (evt) => {
      if (!tapCalibrating) return;
      const pt = clientToVideoCoords(evt.clientX, evt.clientY);
      drawLoupe(pt.x, pt.y);
    });

    els.cameraOverlay.addEventListener("pointerup", async (evt) => {
      if (!tapCalibrating || !pointerAiming) return;
      pointerAiming = false;
      const pt = clientToVideoCoords(evt.clientX, evt.clientY);
      els.loupeCanvas.classList.add("hidden");
      tapCalibrationPoints.push({ x: Number(pt.x.toFixed(1)), y: Number(pt.y.toFixed(1)) });
      drawCalibrationOverlay();

      const count = tapCalibrationPoints.length;
      if (count < 4) {
        els.cameraHint.textContent = `Punkt ${count + 1}/4: Ziehe das Fadenkreuz auf ${CALIBRATION_LABELS[count]} und lasse los.`;
        return;
      }

      tapCalibrating = false;
      try {
        applyBrowserCalibration(tapCalibrationPoints);
        if (backendMode) {
          const res = await apiJson("./api/calibration", {
            method: "PUT",
            body: JSON.stringify({
              if_revision: calibrationRevision,
              source_points: tapCalibrationPoints,
            }),
          });
          calibrationRevision = res.meta.revision;
        }
        els.cameraHint.textContent = "Kalibrierung aktiv. Leeres Board wird automatisch als Referenz gemerkt.";
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    els.audioToggle.addEventListener("click", () => {
      unlockIosAudio();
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
        if (backendMode) {
          const data = await apiJson("./api/match/undo", {
            method: "POST",
            body: JSON.stringify({ if_revision: sessionRevision }),
          });
          sessionRevision = data.meta.revision;
          renderMatchState(data.state);
        } else {
          const state = browserEngine.undoLastDart();
          saveStandaloneArchive();
          renderMatchState(state);
        }
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-miss").addEventListener("click", () => submitDart(0, 0));

    document.getElementById("btn-next-turn").addEventListener("click", async () => {
      try {
        if (backendMode) {
          const data = await apiJson("./api/match/next-turn", {
            method: "POST",
            body: JSON.stringify({ if_revision: sessionRevision }),
          });
          sessionRevision = data.meta.revision;
          renderMatchState(data.state);
        } else {
          const state = browserEngine.nextTurn();
          saveStandaloneArchive();
          renderMatchState(state);
        }
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-recalibrate-ref").addEventListener("click", async () => {
      try {
        if (backendMode) {
          await apiJson("./api/capture/recalibrate-ref", { method: "POST" });
        }
        emptyBoardLuma = null;
        prevDartLuma = null;
        prevFrameLuma = null;
        captureSm.reset();
        updateStatusPill("IDLE");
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
      unlockIosAudio();
      const players = Array.from(els.setupPlayerNames.querySelectorAll("input"))
        .map((inp) => inp.value.trim())
        .filter(Boolean);
      const cfg = {
        mode: setupMode,
        leg_format: els.setupLegFormat.value,
        legs_target: Number(els.setupLegsTarget.value),
        players,
      };
      try {
        if (backendMode) {
          const data = await apiJson("./api/match", {
            method: "POST",
            body: JSON.stringify({
              if_revision: sessionRevision,
              ...cfg,
            }),
          });
          sessionRevision = data.meta.revision;
          renderMatchState(data.state);
        } else {
          browserEngine = new window.DartScoring.BrowserScoringEngine(cfg, [], checkoutGuide);
          saveStandaloneArchive();
          renderMatchState(browserEngine.getState());
        }
        els.setupDialog.close();
      } catch (err) {
        els.feedback.textContent = err.message;
      }
    });

    document.getElementById("btn-open-calibration").addEventListener("click", async () => {
      try {
        let pts = loadStandaloneCalibration() || defaultCanonicalPoints();
        if (backendMode) {
          const cal = await apiJson("./api/calibration");
          calibrationRevision = cal.meta?.revision || 0;
          pts = cal.data?.source_points || pts;
        }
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
        tapCalibrationPoints = pts;
        applyBrowserCalibration(pts);
        if (backendMode) {
          const res = await apiJson("./api/calibration", {
            method: "PUT",
            body: JSON.stringify({
              if_revision: calibrationRevision,
              source_points: pts,
            }),
          });
          calibrationRevision = res.meta.revision;
        }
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
    if (!backendMode) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const basePath = window.location.pathname.endsWith("/")
      ? window.location.pathname
      : `${window.location.pathname}/`;
    const ws = new WebSocket(`${proto}//${window.location.host}${basePath}ws/live`);
    ws.addEventListener("message", (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "state" && msg.payload) {
          updateStatusPill(msg.payload.capture_state, msg.payload.calibrated);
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

  async function detectBackend() {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 1200);
    try {
      const res = await fetch("./api/health", { signal: controller.signal });
      const contentType = res.headers.get("content-type") || "";
      if (!res.ok || !contentType.includes("application/json")) {
        return null;
      }
      const data = await res.json();
      return data && data.status === "ok" ? data : null;
    } catch {
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    }
  }

  async function init() {
    renderBoardSvg();
    buildManualPad();
    bindEvents();
    registerServiceWorker();

    const health = await detectBackend();
    if (health) {
      backendMode = true;
      els.modeSourceBadge.textContent = "Lokal-Backend";
      updateStatusPill(health.capture_state, health.calibrated);
      const match = await apiJson("./api/match");
      sessionRevision = match.meta?.revision || 0;
      renderMatchState(match.state);
      connectWebSocket();
      return;
    }

    backendMode = false;
    els.modeSourceBadge.textContent = "Standalone-PWA";
    const table = await fetch("./checkouts.json").then((r) => r.json());
    checkoutGuide = new window.DartScoring.CheckoutGuide(table);

    let savedArchive = null;
    try {
      const raw = window.localStorage.getItem(STORAGE_MATCH_KEY);
      if (raw) savedArchive = JSON.parse(raw);
    } catch {
      savedArchive = null;
    }

    browserEngine = window.DartScoring.BrowserScoringEngine.fromArchive(savedArchive, checkoutGuide);
    const savedCal = loadStandaloneCalibration();
    updateStatusPill("IDLE", Boolean(savedCal));
    renderMatchState(browserEngine.getState());
  }

  init().catch((err) => {
    els.feedback.textContent = err.message;
  });
})();
