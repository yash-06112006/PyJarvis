// Voice for the chat page: talk to the assistant with the microphone, and let it read replies aloud.
// It uses the speech features built into the browser, so no extra library is needed.
// Voice input works in Chrome and Edge. Reading aloud works in most browsers.

const Voice = (() => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const STORAGE_KEY = "pyjarvis.readAloud";

  const micButton = document.getElementById("mic-button");
  const statusLine = document.getElementById("voice-status");
  const readToggle = document.getElementById("read-aloud");
  const stopButton = document.getElementById("stop-speaking");
  const input = document.getElementById("chat-input");
  const form = document.getElementById("chat-form");

  function setStatus(text) {
    statusLine.textContent = text;
  }

  // ---------- Reading replies aloud ----------

  // Long text is cut into short pieces, because some browsers stop reading long text halfway.
  function splitForSpeech(text, maxLength = 200) {
    const cleaned = text.replace(/[*#`_~|]+/g, " ").replace(/\s+/g, " ").trim();
    if (!cleaned) return [];
    const sentences = cleaned.match(/[^.!?]+[.!?]*\s*/g) || [cleaned];

    const pieces = [];
    let current = "";
    for (const sentence of sentences) {
      if (current && current.length + sentence.length > maxLength) {
        pieces.push(current.trim());
        current = "";
      }
      current += sentence;
      while (current.length > maxLength) {  // one very long sentence: cut it at a space
        let cut = current.lastIndexOf(" ", maxLength);
        if (cut <= 0) cut = maxLength;
        pieces.push(current.slice(0, cut).trim());
        current = current.slice(cut);
      }
    }
    if (current.trim()) pieces.push(current.trim());
    return pieces;
  }

  function readAloudEnabled() {
    try {
      return localStorage.getItem(STORAGE_KEY) === "on";
    } catch (error) {
      return false;  // storage can be blocked in private windows
    }
  }

  function saveReadAloud(enabled) {
    try {
      localStorage.setItem(STORAGE_KEY, enabled ? "on" : "off");
    } catch (error) {
      // Not saved, but it still works for this visit.
    }
  }

  function pickVoice() {
    const voices = synth.getVoices();
    return (
      voices.find((voice) => voice.lang === "en-IN") ||
      voices.find((voice) => voice.lang.startsWith("en")) ||
      null
    );
  }

  function speak(text) {
    if (!synth || !readToggle.checked) return;
    const voice = pickVoice();
    for (const piece of splitForSpeech(text)) {
      const utterance = new SpeechSynthesisUtterance(piece);
      utterance.lang = "en-IN";
      if (voice) utterance.voice = voice;
      synth.speak(utterance);
    }
  }

  function stop() {
    if (synth) synth.cancel();
  }

  if (!synth) {
    readToggle.disabled = true;
    stopButton.disabled = true;
    setStatus("This browser cannot read aloud.");
  } else {
    readToggle.checked = readAloudEnabled();
    readToggle.addEventListener("change", () => {
      saveReadAloud(readToggle.checked);
      if (!readToggle.checked) stop();
    });
    stopButton.addEventListener("click", stop);
  }

  // ---------- Speaking to the assistant ----------

  const ERROR_MESSAGES = {
    "not-allowed": "The microphone is blocked. Allow it in the address bar and try again.",
    "service-not-allowed": "The microphone is blocked. Allow it in the address bar and try again.",
    "no-speech": "I did not hear anything. Try again.",
    "audio-capture": "No microphone was found.",
    "network": "Voice recognition needs an internet connection.",
    "aborted": "",
  };

  let listening = false;

  if (!SpeechRecognition) {
    micButton.disabled = true;
    micButton.title = "Voice input needs Chrome or Edge";
    setStatus("Voice input needs Chrome or Edge. You can still type.");
  } else {
    const recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.interimResults = true;  // show the words while you are still talking
    recognition.continuous = false;     // stop by itself when you finish the sentence

    recognition.onstart = () => {
      listening = true;
      micButton.classList.add("listening");
      micButton.setAttribute("aria-pressed", "true");
      setStatus("Listening...");
    };

    recognition.onresult = (event) => {
      const last = event.results[event.results.length - 1];
      const transcript = Array.from(event.results).map((result) => result[0].transcript).join("").trim();
      input.value = transcript;
      if (last.isFinal && transcript) {
        recognition.stop();
        if (form.requestSubmit) form.requestSubmit();
        else form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      }
    };

    recognition.onerror = (event) => {
      const message = ERROR_MESSAGES[event.error];
      setStatus(message !== undefined ? message : "Voice input stopped (" + event.error + ").");
    };

    recognition.onend = () => {
      listening = false;
      micButton.classList.remove("listening");
      micButton.setAttribute("aria-pressed", "false");
      if (statusLine.textContent === "Listening...") setStatus("");
    };

    micButton.addEventListener("click", () => {
      if (listening) {
        recognition.stop();
        return;
      }
      stop();  // stop reading aloud, so the microphone does not hear the assistant
      setStatus("");
      try {
        recognition.start();
      } catch (error) {
        // start() fails if it is already starting: ignore that.
      }
    });
  }

  return { speak, stop, splitForSpeech };
})();