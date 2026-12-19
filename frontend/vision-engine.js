(() => {
  "use strict";

  const BOARD_SIZE = 600;
  const CENTER_X = 300.0;
  const CENTER_Y = 300.0;
  const R_OUTER_PX = 250.0;
  const ROI_RADIUS_PX = 265;

  const WDF_RADII_MM = Object.freeze({
    INNER_BULL: 6.35,
    OUTER_BULL: 15.9,
    INNER_SINGLE: 99.0,
    TRIPLE_OUTER: 107.0,
    OUTER_SINGLE: 162.0,
    DOUBLE_OUTER: 170.0,
  });

  const SEGMENT_ORDER = Object.freeze([
    20, 1, 18, 4, 13, 6, 10, 15, 2, 17,
    3, 19, 7, 16, 8, 11, 14, 9, 12, 5,
  ]);

  const CALIBRATION_ANCHOR_ANGLES_DEG = Object.freeze([9.0, 99.0, 189.0, 279.0]);

  // Vermessene Standard-Kalibrierung fuer die feste Board-Kamera (normiert 0..1, 3:4)
  const DEFAULT_CAMERA_CALIBRATION_NORM = Object.freeze([
    Object.freeze({ nx: 0.490661, ny: 0.143396 }), // P1: 20 / 1
    Object.freeze({ nx: 0.834052, ny: 0.438275 }), // P2: 6 / 10
    Object.freeze({ nx: 0.330460, ny: 0.794609 }), // P3: 3 / 19
    Object.freeze({ nx: 0.189655, ny: 0.457682 }), // P4: 11 / 14
  ]);

  function defaultCameraCalibrationPoints(width, height) {
    const w = width > 0 ? width : 1392;
    const h = height > 0 ? height : 1855;
    return DEFAULT_CAMERA_CALIBRATION_NORM.map((pt) => ({
      x: Number((pt.nx * w).toFixed(1)),
      y: Number((pt.ny * h).toFixed(1)),
    }));
  }

  function canonicalTargetPoints(boardSize = BOARD_SIZE, rOuterPx = R_OUTER_PX) {
    const cx = boardSize / 2.0;
    const cy = boardSize / 2.0;
    return CALIBRATION_ANCHOR_ANGLES_DEG.map((deg) => {
      const rad = (deg * Math.PI) / 180.0;
      return {
        x: cx + rOuterPx * Math.sin(rad),
        y: cy - rOuterPx * Math.cos(rad),
      };
    });
  }

  function pixelToPolar(x, y, centerX = CENTER_X, centerY = CENTER_Y, rOuterPx = R_OUTER_PX) {
    const dx = x - centerX;
    const dy = y - centerY;
    const rPx = Math.hypot(dx, dy);
    if (rPx === 0.0) {
      return { rMm: 0.0, thetaDeg: 0.0 };
    }
    const rMm = (rPx / rOuterPx) * WDF_RADII_MM.DOUBLE_OUTER;
    let thetaDeg = ((Math.atan2(dx, -dy) * 180.0) / Math.PI) % 360.0;
    if (thetaDeg < 0.0) thetaDeg += 360.0;
    if (thetaDeg >= 360.0 || thetaDeg === 0.0) thetaDeg = 0.0;
    return { rMm, thetaDeg };
  }

  function angleToSegment(thetaDeg) {
    const normalized = ((Math.round(thetaDeg * 1e9) / 1e9) % 360.0 + 360.0) % 360.0;
    const shifted = (normalized + 9.0) % 360.0;
    const idx = Math.floor(shifted / 18.0) % SEGMENT_ORDER.length;
    return SEGMENT_ORDER[idx];
  }

  function pointToScore(x, y, source = "vision") {
    const { rMm: rMmRaw, thetaDeg } = pixelToPolar(x, y);
    const rMm = Math.round(rMmRaw * 1e9) / 1e9;

    if (rMm <= WDF_RADII_MM.INNER_BULL) {
      return { segment: 25, multiplier: 2, points: 50, label: "Bull", source };
    }
    if (rMm <= WDF_RADII_MM.OUTER_BULL) {
      return { segment: 25, multiplier: 1, points: 25, label: "25", source };
    }
    if (rMm > WDF_RADII_MM.DOUBLE_OUTER) {
      return { segment: 0, multiplier: 0, points: 0, label: "Miss", source };
    }

    const segment = angleToSegment(thetaDeg);
    if (rMm <= WDF_RADII_MM.INNER_SINGLE) {
      return { segment, multiplier: 1, points: segment, label: `S${segment}`, source };
    }
    if (rMm <= WDF_RADII_MM.TRIPLE_OUTER) {
      return { segment, multiplier: 3, points: segment * 3, label: `T${segment}`, source };
    }
    if (rMm <= WDF_RADII_MM.OUTER_SINGLE) {
      return { segment, multiplier: 1, points: segment, label: `S${segment}`, source };
    }
    return { segment, multiplier: 2, points: segment * 2, label: `D${segment}`, source };
  }

  function solveLinearSystem8x8(A, b) {
    const n = 8;
    const M = A.map((row, idx) => [...row, b[idx]]);

    for (let col = 0; col < n; col += 1) {
      let pivotRow = col;
      let maxVal = Math.abs(M[col][col]);
      for (let row = col + 1; row < n; row += 1) {
        const val = Math.abs(M[row][col]);
        if (val > maxVal) {
          maxVal = val;
          pivotRow = row;
        }
      }
      if (maxVal < 1e-10) {
        throw new Error("Homography-Matrix ist singulaer (Punkte zu nah oder kollinear).");
      }
      if (pivotRow !== col) {
        const tmp = M[col];
        M[col] = M[pivotRow];
        M[pivotRow] = tmp;
      }

      const pivot = M[col][col];
      for (let j = col; j <= n; j += 1) {
        M[col][j] /= pivot;
      }
      for (let row = 0; row < n; row += 1) {
        if (row === col) continue;
        const factor = M[row][col];
        if (factor === 0) continue;
        for (let j = col; j <= n; j += 1) {
          M[row][j] -= factor * M[col][j];
        }
      }
    }

    return M.map((row) => row[n]);
  }

  function computeHomography(srcPts, dstPts = canonicalTargetPoints()) {
    if (!Array.isArray(srcPts) || srcPts.length !== 4 || !Array.isArray(dstPts) || dstPts.length !== 4) {
      throw new Error("Exakt 4 Punktpaare fuer Homography erforderlich.");
    }
    const A = [];
    const b = [];
    for (let i = 0; i < 4; i += 1) {
      const sx = srcPts[i].x;
      const sy = srcPts[i].y;
      const dx = dstPts[i].x;
      const dy = dstPts[i].y;
      A.push([sx, sy, 1, 0, 0, 0, -dx * sx, -dx * sy]);
      b.push(dx);
      A.push([0, 0, 0, sx, sy, 1, -dy * sx, -dy * sy]);
      b.push(dy);
    }
    const h = solveLinearSystem8x8(A, b);
    return [
      h[0], h[1], h[2],
      h[3], h[4], h[5],
      h[6], h[7], 1.0,
    ];
  }

  function buildWarpLut(srcPts, srcWidth, srcHeight, boardSize = BOARD_SIZE, roiRadius = ROI_RADIUS_PX) {
    // Inverse Homography: Ziel (600x600 Board) -> Quelle (Kamerabild) fuer schnelles Pixel-Lookup
    const invH = computeHomography(canonicalTargetPoints(boardSize, R_OUTER_PX), srcPts);
    const total = boardSize * boardSize;
    const srcIdx = new Int32Array(total);
    srcIdx.fill(-1);

    const cx = boardSize / 2.0;
    const cy = boardSize / 2.0;
    const rSqMax = roiRadius * roiRadius;

    for (let y = 0; y < boardSize; y += 1) {
      const dy = y - cy;
      const rowOffset = y * boardSize;
      for (let x = 0; x < boardSize; x += 1) {
        const dx = x - cx;
        if (dx * dx + dy * dy > rSqMax) continue;

        const w = invH[6] * x + invH[7] * y + invH[8];
        if (Math.abs(w) < 1e-8) continue;

        const sx = Math.round((invH[0] * x + invH[1] * y + invH[2]) / w);
        const sy = Math.round((invH[3] * x + invH[4] * y + invH[5]) / w);
        if (sx >= 0 && sx < srcWidth && sy >= 0 && sy < srcHeight) {
          srcIdx[rowOffset + x] = sy * srcWidth + sx;
        }
      }
    }

    return {
      boardSize,
      srcWidth,
      srcHeight,
      srcIdx,
    };
  }

  function warpToLuma(rgbaData, lut) {
    const len = lut.boardSize * lut.boardSize;
    const luma = new Uint8Array(len);
    const idxMap = lut.srcIdx;

    for (let i = 0; i < len; i += 1) {
      const s = idxMap[i];
      if (s < 0) continue;
      const p = s * 4;
      // Schnelle gewichtete Luminanz
      luma[i] = (rgbaData[p] * 77 + rgbaData[p + 1] * 150 + rgbaData[p + 2] * 29) >> 8;
    }
    return luma;
  }

  function countDiffAndMask(lumaA, lumaB, threshold = 28) {
    const len = lumaA.length;
    const mask = new Uint8Array(len);
    let count = 0;
    for (let i = 0; i < len; i += 1) {
      const d = lumaA[i] - lumaB[i];
      if (d > threshold || d < -threshold) {
        mask[i] = 1;
        count += 1;
      }
    }
    return { count, mask };
  }

  function detectDartTipFromMask(diffMask, width = BOARD_SIZE, height = BOARD_SIZE, minAreaPx = 120) {
    const total = width * height;
    const visited = new Uint8Array(total);
    const queue = new Int32Array(total);

    let bestComponent = null;
    let bestArea = 0;

    for (let i = 0; i < total; i += 1) {
      if (diffMask[i] === 0 || visited[i] === 1) continue;

      let head = 0;
      let tail = 0;
      queue[tail++] = i;
      visited[i] = 1;

      while (head < tail) {
        const curr = queue[head++];
        const cx = curr % width;
        const cy = (curr - cx) / width;

        const neighbors = [
          cx > 0 ? curr - 1 : -1,
          cx + 1 < width ? curr + 1 : -1,
          cy > 0 ? curr - width : -1,
          cy + 1 < height ? curr + width : -1,
        ];
        for (let k = 0; k < 4; k += 1) {
          const nb = neighbors[k];
          if (nb >= 0 && diffMask[nb] === 1 && visited[nb] === 0) {
            visited[nb] = 1;
            queue[tail++] = nb;
          }
        }
      }

      if (tail >= minAreaPx && tail > bestArea) {
        bestArea = tail;
        bestComponent = queue.slice(0, tail);
      }
    }

    if (!bestComponent || bestArea < minAreaPx) {
      return [];
    }

    let sumX = 0;
    let sumY = 0;
    for (let i = 0; i < bestArea; i += 1) {
      const idx = bestComponent[i];
      const x = idx % width;
      const y = (idx - x) / width;
      sumX += x;
      sumY += y;
    }
    const meanX = sumX / bestArea;
    const meanY = sumY / bestArea;

    let cxx = 0;
    let cyy = 0;
    let cxy = 0;
    for (let i = 0; i < bestArea; i += 1) {
      const idx = bestComponent[i];
      const dx = (idx % width) - meanX;
      const dy = (idx - (idx % width)) / width - meanY;
      cxx += dx * dx;
      cyy += dy * dy;
      cxy += dx * dy;
    }

    // Analytische 2x2-Eigenvektor-Berechnung fuer Hauptachse (singularitaetsfrei fuer 0..360 Grad)
    const trace = cxx + cyy;
    const detTerm = Math.sqrt(Math.max(0, (cxx - cyy) * (cxx - cyy) + 4 * cxy * cxy));
    const lambdaMax = 0.5 * (trace + detTerm);

    const cand1x = lambdaMax - cyy;
    const cand1y = cxy;
    const norm1 = Math.hypot(cand1x, cand1y);

    const cand2x = cxy;
    const cand2y = lambdaMax - cxx;
    const norm2 = Math.hypot(cand2x, cand2y);

    let vx = 1;
    let vy = 0;
    if (norm1 >= norm2 && norm1 > 1e-8) {
      vx = cand1x / norm1;
      vy = cand1y / norm1;
    } else if (norm2 > 1e-8) {
      vx = cand2x / norm2;
      vy = cand2y / norm2;
    } else if (cyy > cxx) {
      vx = 0;
      vy = 1;
    }
    const ux = -vy;
    const uy = vx;

    let tMin = Infinity;
    let tMax = -Infinity;
    const projMajor = new Float64Array(bestArea);
    const projMinor = new Float64Array(bestArea);

    for (let i = 0; i < bestArea; i += 1) {
      const idx = bestComponent[i];
      const dx = (idx % width) - meanX;
      const dy = (idx - (idx % width)) / width - meanY;
      const pm = dx * vx + dy * vy;
      const pn = dx * ux + dy * uy;
      projMajor[i] = pm;
      projMinor[i] = pn;
      if (pm < tMin) tMin = pm;
      if (pm > tMax) tMax = pm;
    }

    const span = tMax - tMin;
    if (span < 1e-6) {
      const { rMm, thetaDeg } = pixelToPolar(meanX, meanY);
      return [{ r: rMm, theta: thetaDeg, x: meanX, y: meanY, confidence: 0.5 }];
    }

    let lowMin = Infinity;
    let lowMax = -Infinity;
    let highMin = Infinity;
    let highMax = -Infinity;
    for (let i = 0; i < bestArea; i += 1) {
      const pm = projMajor[i];
      const pn = projMinor[i];
      if (pm <= tMin + 0.25 * span) {
        if (pn < lowMin) lowMin = pn;
        if (pn > lowMax) lowMax = pn;
      }
      if (pm >= tMax - 0.25 * span) {
        if (pn < highMin) highMin = pn;
        if (pn > highMax) highMax = pn;
      }
    }

    const lowWidth = lowMax >= lowMin ? lowMax - lowMin : Infinity;
    const highWidth = highMax >= highMin ? highMax - highMin : Infinity;
    const pickLow = lowWidth <= highWidth;

    let tipSumX = 0;
    let tipSumY = 0;
    let tipCount = 0;
    for (let i = 0; i < bestArea; i += 1) {
      const pm = projMajor[i];
      const match = pickLow ? pm <= tMin + 0.12 * span : pm >= tMax - 0.12 * span;
      if (match) {
        const idx = bestComponent[i];
        const x = idx % width;
        const y = (idx - x) / width;
        tipSumX += x;
        tipSumY += y;
        tipCount += 1;
      }
    }

    const tipX = tipCount > 0 ? tipSumX / tipCount : meanX;
    const tipY = tipCount > 0 ? tipSumY / tipCount : meanY;
    const { rMm, thetaDeg } = pixelToPolar(tipX, tipY);
    const confidence = Math.min(1.0, Math.max(0.25, bestArea / 1500.0));
    return [{ r: rMm, theta: thetaDeg, x: tipX, y: tipY, confidence: Math.round(confidence * 10000) / 10000 }];
  }

  class BrowserCaptureStateMachine {
    constructor({
      settlingMs = 300,
      motionThresholdPx = 100.0,
      minDartAreaPx = 120.0,
      handAreaThresholdPx = 18000.0,
      clearThresholdPx = 80.0,
    } = {}) {
      this.settlingMs = settlingMs;
      this.motionThresholdPx = motionThresholdPx;
      this.minDartAreaPx = minDartAreaPx;
      this.handAreaThresholdPx = handAreaThresholdPx;
      this.clearThresholdPx = clearThresholdPx;
      this.state = "IDLE";
      this._settlingSinceMs = null;
      this._clearSinceMs = null;
      this._suppressedUntilMs = 0;
    }

    suppressTouch(nowMs, durationMs = 1200) {
      this._suppressedUntilMs = Math.max(this._suppressedUntilMs, nowMs + durationMs);
      if (this.state === "MOTION_DETECTED" || this.state === "SETTLING") {
        this.state = "IDLE";
        this._settlingSinceMs = null;
      }
    }

    forceAwaitingClear() {
      this.state = "AWAITING_CLEAR";
      this._settlingSinceMs = null;
      this._clearSinceMs = null;
    }

    reset() {
      this.state = "IDLE";
      this._settlingSinceMs = null;
      this._clearSinceMs = null;
    }

    step(motionAreaPx, newContourAreaPx, diffToEmptyPx, timestampMs, dartCountInTurn) {
      const previous = this.state;

      if (timestampMs < this._suppressedUntilMs) {
        return { state: this.state, previousState: previous, action: "none", timestampMs };
      }

      if (this.state === "IDLE") {
        if (motionAreaPx >= this.motionThresholdPx) {
          this.state = "MOTION_DETECTED";
          this._settlingSinceMs = null;
        }
        return { state: this.state, previousState: previous, action: "none", timestampMs };
      }

      if (this.state === "MOTION_DETECTED") {
        if (motionAreaPx < this.motionThresholdPx) {
          this.state = "SETTLING";
          this._settlingSinceMs = timestampMs;
        }
        return { state: this.state, previousState: previous, action: "none", timestampMs };
      }

      if (this.state === "SETTLING") {
        if (motionAreaPx >= this.motionThresholdPx) {
          this.state = "MOTION_DETECTED";
          this._settlingSinceMs = null;
          return { state: this.state, previousState: previous, action: "none", timestampMs };
        }
        if (this._settlingSinceMs === null) {
          this._settlingSinceMs = timestampMs;
        }
        if (timestampMs - this._settlingSinceMs < this.settlingMs) {
          return { state: this.state, previousState: previous, action: "none", timestampMs };
        }
        this.state = "SCORING";
        this._settlingSinceMs = null;
        return this._evaluateScoring(previous, newContourAreaPx, timestampMs, dartCountInTurn);
      }

      if (this.state === "SCORING") {
        return this._evaluateScoring(previous, newContourAreaPx, timestampMs, dartCountInTurn);
      }

      // AWAITING_CLEAR
      if (diffToEmptyPx <= this.clearThresholdPx && motionAreaPx < this.motionThresholdPx) {
        if (this._clearSinceMs === null) {
          this._clearSinceMs = timestampMs;
        }
        if (timestampMs - this._clearSinceMs >= this.settlingMs) {
          this.state = "IDLE";
          this._clearSinceMs = null;
          return { state: this.state, previousState: previous, action: "board_cleared", timestampMs };
        }
      } else {
        this._clearSinceMs = null;
      }

      return { state: this.state, previousState: previous, action: "none", timestampMs };
    }

    _evaluateScoring(previous, newContourAreaPx, timestampMs, dartCountInTurn) {
      if (newContourAreaPx >= this.handAreaThresholdPx) {
        this.state = "AWAITING_CLEAR";
        this._clearSinceMs = null;
        return { state: this.state, previousState: previous, action: "hand_detected", timestampMs };
      }
      if (newContourAreaPx < this.minDartAreaPx) {
        this.state = "IDLE";
        return { state: this.state, previousState: previous, action: "ignore_bounce_out", timestampMs };
      }
      if (dartCountInTurn >= 2) {
        this.state = "AWAITING_CLEAR";
        this._clearSinceMs = null;
      } else {
        this.state = "IDLE";
      }
      return { state: this.state, previousState: previous, action: "score_dart", timestampMs };
    }
  }

  window.DartVision = {
    BOARD_SIZE,
    R_OUTER_PX,
    ROI_RADIUS_PX,
    WDF_RADII_MM,
    SEGMENT_ORDER,
    DEFAULT_CAMERA_CALIBRATION_NORM,
    defaultCameraCalibrationPoints,
    canonicalTargetPoints,
    pixelToPolar,
    angleToSegment,
    pointToScore,
    computeHomography,
    buildWarpLut,
    warpToLuma,
    countDiffAndMask,
    detectDartTipFromMask,
    BrowserCaptureStateMachine,
  };
})();
