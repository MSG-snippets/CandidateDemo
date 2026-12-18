/**
 * Standalone AI Interviewer Avatar Engine (Zero External Dependencies)
 *
 * Features:
 * 1. Natural randomized eye blinking (plus occasional natural double-blink) between open-eye and closed-eye PNGs.
 * 2. Speaking State (.speaking): 3 concentric expanding wave rings, 5-bar audio equalizer, Web Speech API female TTS,
 *    and word/syllable boundary-driven mouth lip-sync overlay on <canvas>.
 * 3. Listening State (.listening): Rotating dashed neon halo + pulsing glow while candidate speaks via mic.
 */
class AvatarEngine {
  constructor(options = {}) {
    this.assetBasePath = (options.assetBasePath || "/assets/avatars").replace(/\/+$/, "");

    this.avatars = {
      ananya: {
        card: document.getElementById("avatar-card-ananya"),
        badge: document.getElementById("badge-ananya"),
        canvas: document.querySelector("#avatar-card-ananya .lip-sync-canvas"),
        mouthNorm: { x: 0.5, y: 0.432, w: 0.088, h: 0.028 },
        pitch: 1.08,
        rate: 1.0,
      },
      kavya: {
        card: document.getElementById("avatar-card-kavya"),
        badge: document.getElementById("badge-kavya"),
        canvas: document.querySelector("#avatar-card-kavya .lip-sync-canvas"),
        mouthNorm: { x: 0.5, y: 0.438, w: 0.086, h: 0.026 },
        pitch: 1.12,
        rate: 0.96,
      },
    };

    this.voices = [];
    this.speakingAvatar = null;
    this.mouthEnergy = 0;
    this.targetMouthEnergy = 0;
    this.lipSyncEnabled = true;
    this.ttsEnabled = true;

    this._preloadImages();
    this._startBlinkLoop("ananya");
    this._startBlinkLoop("kavya");
    this._startMouthAnimLoop();
    this._initVoices();
  }

  _preloadImages() {
    [
      `${this.assetBasePath}/ananya-open.png`,
      `${this.assetBasePath}/ananya-closed.png`,
      `${this.assetBasePath}/kavya-open.png`,
      `${this.assetBasePath}/kavya-closed.png`,
    ].forEach((src) => {
      const img = new Image();
      img.src = src;
    });
  }

  _startBlinkLoop(id) {
    const scheduleNext = () => {
      const delay = 2300 + Math.random() * 3200;
      setTimeout(() => {
        const card = this.avatars[id]?.card;
        if (!card) return;
        card.classList.add("blinking");
        setTimeout(() => {
          card.classList.remove("blinking");
          if (Math.random() < 0.2) {
            setTimeout(() => {
              card.classList.add("blinking");
              setTimeout(() => card.classList.remove("blinking"), 115);
            }, 140);
          }
          scheduleNext();
        }, 125);
      }, delay);
    };
    scheduleNext();
  }

  _initVoices() {
    if (!("speechSynthesis" in window)) return;
    const populate = () => {
      this.voices = window.speechSynthesis.getVoices() || [];
      this._populateSelect("voice-select-ananya", [
        "neerja",
        "aria",
        "jenny",
        "zira",
        "samantha",
        "female",
        "google us english",
      ]);
      this._populateSelect("voice-select-kavya", [
        "heera",
        "sonia",
        "libby",
        "victoria",
        "veena",
        "google uk english female",
        "zira",
        "female",
      ]);
    };
    populate();
    window.speechSynthesis.onvoiceschanged = populate;
  }

  _populateSelect(selectId, preferredKeywords) {
    const select = document.getElementById(selectId);
    if (!select) return;

    const englishVoices = this.voices.filter((v) => v.lang && v.lang.toLowerCase().startsWith("en"));
    const list = englishVoices.length > 0 ? englishVoices : this.voices;

    select.innerHTML = "";
    if (list.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "Browser Default Voice";
      select.appendChild(opt);
      return;
    }

    let bestIndex = 0;
    for (let i = 0; i < list.length; i++) {
      const nameLower = `${list[i].name} ${list[i].voiceURI}`.toLowerCase();
      if (preferredKeywords.some((kw) => nameLower.includes(kw))) {
        bestIndex = i;
        break;
      }
    }

    list.forEach((voice, idx) => {
      const opt = document.createElement("option");
      opt.value = voice.name;
      opt.textContent = `${voice.name} (${voice.lang})`;
      if (idx === bestIndex) opt.selected = true;
      select.appendChild(opt);
    });
  }

  setActiveSpeaker(id) {
    Object.keys(this.avatars).forEach((key) => {
      const { card, badge } = this.avatars[key];
      if (!card) return;
      const isActive = key === id;
      card.classList.toggle("active-speaker", isActive);
      if (badge && !card.classList.contains("speaking") && !card.classList.contains("listening")) {
        badge.textContent = isActive ? "Ready" : "Standby";
      }
    });
  }

  setListening(id, isListening) {
    Object.keys(this.avatars).forEach((key) => {
      const { card, badge } = this.avatars[key];
      if (!card) return;
      const active = key === id && isListening;
      card.classList.toggle("listening", active);
      if (active) {
        card.classList.remove("speaking");
        if (badge) badge.textContent = "Listening...";
      } else if (badge && !card.classList.contains("speaking")) {
        badge.textContent = card.classList.contains("active-speaker") ? "Ready" : "Standby";
      }
    });
  }

  _setSpeakingState(id, isSpeaking) {
    this.speakingAvatar = isSpeaking ? id : null;
    if (!isSpeaking) {
      this.targetMouthEnergy = 0;
    }
    Object.keys(this.avatars).forEach((key) => {
      const { card, badge } = this.avatars[key];
      if (!card) return;
      const speaking = key === id && isSpeaking;
      card.classList.toggle("speaking", speaking);
      if (speaking) {
        card.classList.remove("listening");
        card.classList.add("active-speaker");
        if (badge) badge.textContent = "Speaking";
      } else if (badge && !card.classList.contains("listening")) {
        badge.textContent = card.classList.contains("active-speaker") ? "Ready" : "Standby";
      }
    });
  }

  _startMouthAnimLoop() {
    const tick = (now) => {
      if (this.speakingAvatar && this.lipSyncEnabled) {
        const cadence = 0.28 + 0.22 * Math.sin(now * 0.018);
        this.targetMouthEnergy = Math.max(this.targetMouthEnergy * 0.88, cadence);
      } else {
        this.targetMouthEnergy = 0;
      }

      this.mouthEnergy += (this.targetMouthEnergy - this.mouthEnergy) * 0.35;
      this._renderMouthOverlays();
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  _renderMouthOverlays() {
    Object.entries(this.avatars).forEach(([key, av]) => {
      const ctx = av.canvas?.getContext("2d");
      if (!ctx) return;
      const w = av.canvas.width;
      const h = av.canvas.height;
      ctx.clearRect(0, 0, w, h);

      if (key !== this.speakingAvatar || !this.lipSyncEnabled || this.mouthEnergy < 0.04) {
        return;
      }

      const cx = av.mouthNorm.x * w;
      const cy = av.mouthNorm.y * h;
      const rx = av.mouthNorm.w * w * (0.45 + 0.12 * this.mouthEnergy);
      const ry = av.mouthNorm.h * h * (0.25 + 1.15 * this.mouthEnergy);

      ctx.save();
      const grad = ctx.createRadialGradient(cx, cy, 1, cx, cy, Math.max(rx, ry));
      grad.addColorStop(0, `rgba(42, 16, 22, ${0.72 * this.mouthEnergy})`);
      grad.addColorStop(0.65, `rgba(110, 42, 52, ${0.42 * this.mouthEnergy})`);
      grad.addColorStop(1, "rgba(110, 42, 52, 0)");

      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    });
  }

  stopSpeaking() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    this._setSpeakingState(null, false);
  }

  speak(id, text) {
    this.setActiveSpeaker(id);
    if (!this.ttsEnabled || !("speechSynthesis" in window) || !text) {
      this._setSpeakingState(id, true);
      const duration = Math.min(4500, Math.max(1500, (text || "").length * 42));
      setTimeout(() => this._setSpeakingState(id, false), duration);
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const selectId = id === "kavya" ? "voice-select-kavya" : "voice-select-ananya";
    const chosenName = document.getElementById(selectId)?.value;
    const voiceObj = this.voices.find((v) => v.name === chosenName);
    if (voiceObj) utterance.voice = voiceObj;

    utterance.pitch = this.avatars[id]?.pitch ?? 1.0;
    utterance.rate = this.avatars[id]?.rate ?? 1.0;

    utterance.onstart = () => {
      this._setSpeakingState(id, true);
    };
    utterance.onboundary = () => {
      this.targetMouthEnergy = 0.72 + Math.random() * 0.28;
    };
    utterance.onend = () => {
      this._setSpeakingState(id, false);
    };
    utterance.onerror = () => {
      this._setSpeakingState(id, false);
    };

    window.speechSynthesis.speak(utterance);
  }
}

window.AvatarEngine = AvatarEngine;
