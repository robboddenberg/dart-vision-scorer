(() => {
  "use strict";

  class CheckoutGuide {
    constructor(table = {}) {
      this._table = table;
    }

    suggest(remaining, dartsLeft) {
      if (dartsLeft !== 1 && dartsLeft !== 2 && dartsLeft !== 3) {
        return null;
      }
      const entry = this._table[String(remaining)];
      if (!entry) {
        return null;
      }
      const path = entry[String(dartsLeft)];
      return Array.isArray(path) ? [...path] : null;
    }
  }

  function makeEventId() {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID().replace(/-/g, "");
    }
    return `${Date.now().toString(16)}${Math.random().toString(16).slice(2, 10)}`;
  }

  class BrowserScoringEngine {
    constructor(config, events = [], checkoutGuide = null) {
      this.config = this._normalizeConfig(config);
      this._events = Array.isArray(events) ? [...events] : [];
      this._checkoutGuide = checkoutGuide || new CheckoutGuide();
    }

    _normalizeConfig(raw) {
      const mode = raw && Number(raw.mode) === 301 ? 301 : 501;
      const legFormat = raw && raw.leg_format === "best_of" ? "best_of" : "first_to";
      let legsTarget = raw && Number.isInteger(Number(raw.legs_target)) ? Number(raw.legs_target) : 3;
      if (legsTarget < 1) legsTarget = 1;
      if (legFormat === "best_of" && legsTarget % 2 === 0) {
        legsTarget += 1;
      }
      const players = Array.isArray(raw?.players) && raw.players.length > 0
        ? raw.players.slice(0, 4).map((p, idx) => String(p || `Spieler ${idx + 1}`).trim() || `Spieler ${idx + 1}`)
        : ["Spieler 1", "Spieler 2"];

      return {
        mode,
        leg_format: legFormat,
        legs_target: legsTarget,
        players,
      };
    }

    get legsToWin() {
      if (this.config.leg_format === "first_to") {
        return this.config.legs_target;
      }
      return Math.floor(this.config.legs_target / 2) + 1;
    }

    getState() {
      return this._replay(this._events);
    }

    recordDart(score, hit = null, eventId = null, timestampUtc = null) {
      const current = this.getState();
      if (current.winner_index !== null) {
        throw new Error("Match ist bereits beendet.");
      }
      const dartInTurn = current.current_turn_darts.length + 1;
      if (dartInTurn < 1 || dartInTurn > 3) {
        throw new Error("Ungueltiger Dart-Slot innerhalb der Aufnahme.");
      }
      const turnIndex = Math.floor(
        this._events.filter((ev) => ev.leg_index === current.current_leg_index).length / 3
      );
      const event = {
        event_id: eventId || makeEventId(),
        player_index: current.current_player_index,
        leg_index: current.current_leg_index,
        turn_index: turnIndex,
        dart_in_turn: dartInTurn,
        score: {
          segment: score.segment,
          multiplier: score.multiplier,
          points: score.points,
          label: score.label,
          source: score.source || "manual",
        },
        hit: hit || null,
        timestamp_utc: timestampUtc || new Date().toISOString(),
      };
      this._events.push(event);
      return this.getState();
    }

    patchDart(eventId, newScore) {
      let updated = false;
      this._events = this._events.map((ev) => {
        if (ev.event_id === eventId) {
          updated = true;
          return {
            ...ev,
            score: {
              segment: newScore.segment,
              multiplier: newScore.multiplier,
              points: newScore.points,
              label: newScore.label,
              source: newScore.source || "override",
            },
          };
        }
        return ev;
      });
      if (!updated) {
        throw new Error(`Unbekannte event_id: ${eventId}`);
      }
      return this.getState();
    }

    undoLastDart() {
      if (this._events.length > 0) {
        this._events.pop();
      }
      return this.getState();
    }

    nextTurn() {
      const current = this.getState();
      if (current.winner_index !== null) {
        return current;
      }
      const missing = 3 - current.current_turn_darts.length;
      for (let i = 0; i < missing; i += 1) {
        this.recordDart({ segment: 0, multiplier: 0, points: 0, label: "Miss", source: "manual" });
      }
      return this.getState();
    }

    toArchive() {
      return {
        config: this.config,
        events: [...this._events],
      };
    }

    static fromArchive(archive, checkoutGuide = null) {
      return new BrowserScoringEngine(
        archive?.config || { mode: 501, leg_format: "first_to", legs_target: 3, players: ["Spieler 1", "Spieler 2"] },
        Array.isArray(archive?.events) ? archive.events : [],
        checkoutGuide
      );
    }

    _replay(events) {
      const numPlayers = this.config.players.length;
      let remaining = new Array(numPlayers).fill(this.config.mode);
      const legsWon = new Array(numPlayers).fill(0);
      const completedDarts = new Array(numPlayers).fill(0);
      const completedPoints = new Array(numPlayers).fill(0);

      let currentLegIndex = 0;
      let currentPlayerIndex = 0;
      let visitStartRemaining = remaining[currentPlayerIndex];
      let currentTurnDarts = [];
      let winnerIndex = null;
      let lastEventStatus = "ok";

      for (const ev of events) {
        if (winnerIndex !== null) break;

        const p = currentPlayerIndex;
        const newRem = remaining[p] - ev.score.points;
        const isDoubleFinish = ev.score.multiplier === 2;

        if (newRem < 0 || newRem === 1 || (newRem === 0 && !isDoubleFinish)) {
          remaining[p] = visitStartRemaining;
          completedDarts[p] += 3;
          currentTurnDarts = [];
          currentPlayerIndex = (p + 1) % numPlayers;
          visitStartRemaining = remaining[currentPlayerIndex];
          lastEventStatus = "bust";
          continue;
        }

        if (newRem === 0 && isDoubleFinish) {
          const dartsUsed = currentTurnDarts.length + 1;
          completedPoints[p] += visitStartRemaining;
          completedDarts[p] += dartsUsed;
          remaining[p] = 0;
          legsWon[p] += 1;
          currentTurnDarts = [];

          if (legsWon[p] >= this.legsToWin) {
            winnerIndex = p;
            lastEventStatus = "match_won";
          } else {
            currentLegIndex += 1;
            remaining = new Array(numPlayers).fill(this.config.mode);
            currentPlayerIndex = currentLegIndex % numPlayers;
            visitStartRemaining = remaining[currentPlayerIndex];
            lastEventStatus = "leg_won";
          }
          continue;
        }

        remaining[p] = newRem;
        currentTurnDarts.push(ev);
        lastEventStatus = "ok";

        if (currentTurnDarts.length === 3) {
          completedPoints[p] += visitStartRemaining - remaining[p];
          completedDarts[p] += 3;
          currentTurnDarts = [];
          currentPlayerIndex = (p + 1) % numPlayers;
          visitStartRemaining = remaining[currentPlayerIndex];
        }
      }

      const players = this.config.players.map((name, idx) => {
        let darts = completedDarts[idx];
        let points = completedPoints[idx];
        if (winnerIndex === null && idx === currentPlayerIndex && currentTurnDarts.length > 0) {
          darts += currentTurnDarts.length;
          points += visitStartRemaining - remaining[idx];
        }
        const avg = darts > 0 ? Math.round(((points / darts) * 3.0) * 100) / 100 : 0.0;
        return {
          name,
          remaining: remaining[idx],
          legs_won: legsWon[idx],
          darts_thrown: darts,
          points_scored: points,
          three_dart_average: avg,
        };
      });

      let checkoutSuggestion = null;
      if (winnerIndex === null) {
        const dartsLeft = 3 - currentTurnDarts.length;
        checkoutSuggestion = this._checkoutGuide.suggest(remaining[currentPlayerIndex], dartsLeft);
      }

      return {
        config: this.config,
        legs_to_win: this.legsToWin,
        current_leg_index: currentLegIndex,
        current_player_index: currentPlayerIndex,
        current_turn_darts: [...currentTurnDarts],
        players,
        checkout_suggestion: checkoutSuggestion,
        winner_index: winnerIndex,
        last_event_status: lastEventStatus,
        events: [...events],
      };
    }
  }

  window.DartScoring = {
    CheckoutGuide,
    BrowserScoringEngine,
  };
})();
