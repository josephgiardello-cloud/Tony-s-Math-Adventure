"use strict";
(() => {
  if (location.hash === "#feedback" || location.hash === "#main") {
    document.querySelector(location.hash)?.focus();
  }
  document.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    const disclosure = document.activeElement?.closest("details[open]");
    if (disclosure) {
      disclosure.open = false;
      disclosure.querySelector("summary")?.focus();
      event.preventDefault();
    }
  });
  const synth = window.speechSynthesis;
  const status = document.getElementById("speech-status");
  const read = document.getElementById("read-aloud");
  const stop = document.getElementById("stop-reading");
  if (synth) synth.cancel();
  stop?.addEventListener("click", () => {
    synth?.cancel();
    status.textContent = "Reading stopped.";
  });
  function spokenMath(root) {
    const copy = root.cloneNode(true);
    copy.querySelectorAll("math").forEach(math => math.replaceWith(math.getAttribute("aria-label") || math.textContent));
    copy.querySelectorAll('svg, button, input, select, [aria-hidden="true"]').forEach(node => node.remove());
    return copy.textContent.replace(/×/g, " times ").replace(/÷/g, " divided by ")
      .replace(/−/g, " minus ").replace(/≤/g, " less than or equal to ").replace(/≥/g, " greater than or equal to ")
      .replace(/²/g, " squared ").replace(/³/g, " cubed ").replace(/=/g, " equals ").replace(/\s+/g, " ").trim();
  }
  read?.addEventListener("click", () => {
    const voices = synth?.getVoices().filter(voice => voice.localService && voice.lang.toLowerCase().startsWith("en")) || [];
    if (!voices.length) {
      status.textContent = "No local English voice is available. No online voice was used. You can continue with the visible text or your screen reader.";
      return;
    }
    synth.cancel();
    const text = spokenMath(document.getElementById("activity"));
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voices[0];
    utterance.volume = Number(document.body.dataset.speechVolume);
    utterance.rate = Number(document.body.dataset.speechRate);
    utterance.lang = voices[0].lang;
    utterance.onend = () => { status.textContent = "Reading finished."; };
    utterance.onerror = () => { status.textContent = "Local reading stopped or failed. The complete activity text remains visible."; };
    const captions = document.getElementById("captions");
    if (captions) captions.textContent = text;
    status.textContent = "Reading with a local voice. Use Stop reading to stop.";
    synth.speak(utterance);
  });
  if (document.body.dataset.question) {
    const timing = paused => {
      const body = new URLSearchParams({ question: document.body.dataset.question, paused: String(paused),
        profile_context: document.body.dataset.profileContext });
      fetch("/timing", { method: "POST", body, keepalive: true }).then(response => {
        if (!response.ok) throw new Error("Visible-time update rejected");
      }).catch(() => {
        if (document.body.dataset.timingUnavailable || document.hidden) return;
        const notice = document.createElement("p");
        notice.setAttribute("role", "status");
        notice.textContent = "Visible-time tracking was interrupted. You may continue: answers have no time limit, but response-time estimates may be inaccurate.";
        document.querySelector("main").append(notice);
        document.body.dataset.timingUnavailable = "true";
      });
    };
    document.addEventListener("visibilitychange", () => timing(document.hidden));
    window.addEventListener("blur", () => timing(true));
    window.addEventListener("focus", () => timing(false));
    window.addEventListener("pagehide", () => { timing(true); synth?.cancel(); });
    timing(document.hidden || !document.hasFocus());
  } else {
    window.addEventListener("pagehide", () => synth?.cancel());
  }
})();
