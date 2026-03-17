// ─────────────────────────────────────────────────────────────────────────────
// recorder.js  –  Lexi-Stream audio recorder + hybrid live transcription
//
//  MediaRecorder
//  ─────────────
//  • Reads RECORD_MAX_SECONDS injected by record.html (falls back to 120 s).
//  • Records in 3-second timeslices so audio chunks are available for the
//    backend transcription fallback without changing the final saved blob.
//  • Progress bar: green → orange at 70 % → red at 90 %.
//  • Timer digits mirror the same colour states; red pulses when ≥ 90 %.
//  • Auto-stops exactly at the limit.
//  • All original save / upload / playback behaviour is preserved.
//
//  Live Transcription  –  hybrid strategy
//  ───────────────────────────────────────
//  TIER 1  Web Speech API  (Chrome / Edge / Safari)
//    • continuous + interimResults = true → true word-by-word display.
//    • Current word highlighted + underlined in the panel.
//    • Auto-restarts on silence so it never drops mid-recording.
//
//  TIER 2  Backend chunk transcription  (automatic fallback)
//    • Triggered automatically if the Speech API fires a "network" error
//      (common in Brave, Firefox, or any browser that blocks Google's
//      cloud speech service).
//    • Every time a 3-second audio chunk arrives the script assembles the
//      full growing WebM blob and POSTs it to /transcribe_chunk.
//    • The Flask endpoint uses the Python SpeechRecognition library and
//      returns the full transcript seen so far as JSON.
//    • The panel replaces its text with the latest returned transcript,
//      giving a "growing sentence" update every ~3–5 seconds.
//    • A status badge tells the user which tier is active so they are
//      never left wondering why there is a short delay.
// ─────────────────────────────────────────────────────────────────────────────

"use strict";

/* ══════════════════════════════════════════════════════════════════════════════
   1.  CONFIGURATION
   ══════════════════════════════════════════════════════════════════════════════ */

var LIMIT =
  typeof RECORD_MAX_SECONDS !== "undefined" && RECORD_MAX_SECONDS > 0
    ? RECORD_MAX_SECONDS
    : 120;

var WARN_PCT = 0.7; // 70 % → orange
var DANGER_PCT = 0.9; // 90 % → red + pulse
var CHUNK_MS = 1800; // Snappy timeslice for near-instant feedback (1.8s)
var MIN_CHUNKS_TO_SEND = 1; // Start transcribing as soon as the first chunk arrives
var CHUNK_TIMEOUT_MS = 15000; // Lowered timeout for faster recovery (15s)
var SERVER_WINDOW_SIZE = 6; // Send last ~10-12s of audio to keep requests small and fast
// unlock transcriptionPending so the next chunk fires

/* ══════════════════════════════════════════════════════════════════════════════
   2.  MEDIARECORDER STATE
   ══════════════════════════════════════════════════════════════════════════════ */

var mediaRecorder = null;
var audioChunks = []; // all chunks – used for both playback blob and backend transcription
var startTime = 0;
var timerInterval = null;
var duration = 0;
var limitReached = false;

/* ══════════════════════════════════════════════════════════════════════════════
   3.  SPEECH RECOGNITION STATE
   ══════════════════════════════════════════════════════════════════════════════ */

// Tier-1: browser Web Speech API
var SpeechRecognitionAPI =
  window.SpeechRecognition || window.webkitSpeechRecognition || null;

var recognition = null;
var recognitionActive = false; // true while recording is in progress
var finalTranscriptText = ""; // accumulates all finalised text (tier-1)

// Tier-2: backend chunk transcription
var useBackendFallback = false; // true once tier-1 hits a network error
var transcriptionPending = false; // prevents concurrent backend requests
var lastBackendTranscript = ""; // last full transcript returned by backend
var chunkTimeoutId = null; // safety timer – unlocks transcriptionPending after CHUNK_TIMEOUT_MS

/* ══════════════════════════════════════════════════════════════════════════════
   4.  DOM REFERENCES  –  recorder controls
   ══════════════════════════════════════════════════════════════════════════════ */

var startRecordBtn = document.getElementById("startRecord");
var stopRecordBtn = document.getElementById("stopRecord");
var recordingStatus = document.getElementById("recordingStatus");
var timerEl = document.getElementById("timer");
var audioPlayback = document.getElementById("audioPlayback");
var recordForm = document.getElementById("recordForm");
var audioFileInput = document.getElementById("audioFile");
var durationInput = document.getElementById("durationInput");
var progressFill = document.getElementById("recProgressFill");
var timeLeftLabel = document.getElementById("timeLeftLabel");
var transcriptInput = document.getElementById("transcriptInput");

/* ══════════════════════════════════════════════════════════════════════════════
   5.  DOM REFERENCES  –  live transcription panel
   ══════════════════════════════════════════════════════════════════════════════ */

var liveTranscriptPanel = document.getElementById("liveTranscriptPanel");
var liveTranscriptBox = document.getElementById("liveTranscriptBox");
var liveTranscriptDot = document.getElementById("liveTranscriptDot");
var transcriptPlaceholder = document.getElementById("transcriptPlaceholder");
var finalTranscriptEl = document.getElementById("finalTranscript");
var interimTranscriptEl = document.getElementById("interimTranscript");
var transcriptCursor = document.getElementById("transcriptCursor");
var wordCountLabel = document.getElementById("wordCountLabel");
var speechAPIStatus = document.getElementById("speechAPIStatus");

/* ══════════════════════════════════════════════════════════════════════════════
   6.  UTILITY HELPERS
   ══════════════════════════════════════════════════════════════════════════════ */

function formatTime(s) {
  var total = Math.max(0, Math.floor(s));
  var m = Math.floor(total / 60);
  var sec = total % 60;
  return String(m).padStart(2, "0") + ":" + String(sec).padStart(2, "0");
}

function setStateClass(el, state) {
  if (!el) return;
  el.classList.remove("warn", "danger");
  if (state) el.classList.add(state);
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function countWords(str) {
  var t = str.trim();
  return t ? t.split(/\s+/).filter(Boolean).length : 0;
}

function scrollTranscriptToBottom() {
  if (liveTranscriptBox) {
    liveTranscriptBox.scrollTop = liveTranscriptBox.scrollHeight;
  }
}

function setStatus(text, isWarn) {
  if (!speechAPIStatus) return;
  speechAPIStatus.textContent = text;

  // Remove all mode classes first
  speechAPIStatus.classList.remove(
    "warn-text",
    "live-mode",
    "server-mode",
    "done-mode",
  );

  if (isWarn) {
    speechAPIStatus.classList.add("warn-text");
  } else if (text === "live") {
    speechAPIStatus.classList.add("live-mode");
  } else if (text === "\u2699 server mode") {
    speechAPIStatus.classList.add("server-mode");
  } else if (text === "done") {
    speechAPIStatus.classList.add("done-mode");
  }
}

/* ══════════════════════════════════════════════════════════════════════════════
   7.  TIMER / PROGRESS BAR  (called ~10× per second while recording)
   ══════════════════════════════════════════════════════════════════════════════ */

function updateTimer() {
  duration = (Date.now() - startTime) / 1000;
  var pct = Math.min(duration / LIMIT, 1.0);
  var remaining = Math.max(LIMIT - duration, 0);

  if (timerEl) timerEl.textContent = formatTime(duration);

  if (progressFill) {
    progressFill.style.width = (pct * 100).toFixed(1) + "%";
    if (pct >= DANGER_PCT) setStateClass(progressFill, "danger");
    else if (pct >= WARN_PCT) setStateClass(progressFill, "warn");
    else setStateClass(progressFill, "");
  }

  if (timerEl) {
    if (pct >= DANGER_PCT) setStateClass(timerEl, "danger");
    else if (pct >= WARN_PCT) setStateClass(timerEl, "warn");
    else setStateClass(timerEl, "");
  }

  if (timeLeftLabel) {
    timeLeftLabel.textContent = formatTime(remaining) + " remaining";
    if (remaining <= 10) setStateClass(timeLeftLabel, "danger");
    else if (remaining <= 30) setStateClass(timeLeftLabel, "warn");
    else setStateClass(timeLeftLabel, "");
  }

  if (duration >= LIMIT && !limitReached) {
    limitReached = true;
    stopRecording(true);
  }
}

/* ══════════════════════════════════════════════════════════════════════════════
   8.  TIER-1  WEB SPEECH API – SETUP
   ══════════════════════════════════════════════════════════════════════════════ */

function initRecognition() {
  if (!SpeechRecognitionAPI) return false;

  recognition = new SpeechRecognitionAPI();
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.lang = "en-US";
  recognition.maxAlternatives = 1;

  // ── Start handler ───────────────────────────────────────────────────────
  // Fires when the API has successfully opened the audio connection.
  // At this point we know tier-1 is actually working.
  recognition.onstart = function () {
    if (!useBackendFallback) {
      setStatus("live", false);
    }
  };

  // ── Result handler ──────────────────────────────────────────────────────
  recognition.onresult = function (event) {
    var interimText = "";

    for (var i = event.resultIndex; i < event.results.length; i++) {
      var seg = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        finalTranscriptText += seg + " ";
      } else {
        interimText += seg;
      }
    }

    renderTranscriptTier1(interimText);
  };

  // ── Error handler ───────────────────────────────────────────────────────
  recognition.onerror = function (event) {
    if (event.error === "no-speech" || event.error === "aborted") return;

    if (event.error === "network" && !useBackendFallback) {
      // Browser's speech service is blocked (Brave shields, no internet, etc.)
      // Silently switch to the backend fallback tier.
      useBackendFallback = true;
      recognitionActive = false;

      // DO NOT clear finalTranscriptText here. We want to keep what we have
      // and let the server continue from the start of the audio chunks.
      try {
        recognition.stop();
      } catch (e) {
        /* ignore */
      }

      // Update the panel UI for backend mode
      if (finalTranscriptEl) finalTranscriptEl.textContent = "";
      if (interimTranscriptEl) interimTranscriptEl.innerHTML = "";
      if (transcriptPlaceholder) {
        transcriptPlaceholder.style.display = "";
        transcriptPlaceholder.textContent =
          "Keep speaking \u2014 first transcript appears after ~4 seconds of audio\u2026";
      }
      if (transcriptCursor) transcriptCursor.classList.add("hidden");

      setStatus("\u2699 server mode", false);
      return;
    }

    // Any other error – log and surface
    console.warn("[LexiStream] SpeechRecognition error:", event.error);
    setStatus("\u26A0 " + event.error, true);
  };

  // ── End handler ─────────────────────────────────────────────────────────
  // Auto-restart when the session times out on silence, unless we already
  // switched to backend mode or recording has stopped.
  recognition.onend = function () {
    if (recognitionActive && !useBackendFallback) {
      try {
        recognition.start();
      } catch (e) {
        /* race-condition: ignore */
      }
    }
  };

  return true;
}

/* ══════════════════════════════════════════════════════════════════════════════
   9.  TIER-1  RENDER TRANSCRIPT (word-by-word with current-word highlight)
   ══════════════════════════════════════════════════════════════════════════════ */

/**
 * Update the panel with latest final + interim text.
 *
 * Visual layout:
 *   [solid finalised words] [faint earlier interim] [HIGHLIGHTED current word] |cursor|
 *
 * @param {string} interimText  Raw interim string from the recognition engine.
 */
function renderTranscriptTier1(interimText) {
  // Hide placeholder once any speech has arrived
  if (transcriptPlaceholder) {
    var hasContent = finalTranscriptText.trim() || interimText.trim();
    transcriptPlaceholder.style.display = hasContent ? "none" : "";
  }

  // Finalised words
  if (finalTranscriptEl) {
    finalTranscriptEl.textContent = finalTranscriptText;
  }

  // Interim: split "already-passed" words vs "current word"
  if (interimTranscriptEl) {
    var trimmed = interimText.trimEnd();

    if (!trimmed) {
      interimTranscriptEl.innerHTML = "";
    } else {
      // Split preserving whitespace tokens so we can re-join exactly
      var tokens = trimmed.split(/(\s+)/);
      var lastIdx = -1;
      for (var i = tokens.length - 1; i >= 0; i--) {
        if (tokens[i].trim() !== "") {
          lastIdx = i;
          break;
        }
      }

      if (lastIdx === -1) {
        interimTranscriptEl.innerHTML =
          '<span class="transcript-interim-old">' +
          escapeHtml(trimmed) +
          "</span>";
      } else {
        var preceding = tokens.slice(0, lastIdx).join("");
        var current = tokens[lastIdx];
        var html = "";
        if (preceding) {
          html +=
            '<span class="transcript-interim-old">' +
            escapeHtml(preceding) +
            "</span>";
        }
        html +=
          '<span class="transcript-interim-new">' +
          escapeHtml(current) +
          "</span>";
        interimTranscriptEl.innerHTML = html;
      }
    }
  }

  // Word count
  updateWordCount(finalTranscriptText + " " + interimText);

  // Cursor: visible only while interim text exists
  if (transcriptCursor) {
    if (interimText.trim()) {
      transcriptCursor.classList.remove("hidden");
    } else {
      transcriptCursor.classList.add("hidden");
    }
  }

  scrollTranscriptToBottom();
}

/* ══════════════════════════════════════════════════════════════════════════════
   10. TIER-2  BACKEND CHUNK TRANSCRIPTION
   ══════════════════════════════════════════════════════════════════════════════ */

/**
 * Build a compact audio blob for fast transcription.
 * 
 * We send only the most recent chunks to keep the payload small (fast upload).
 * chunk[0] is always included for the WebM header.
 */
function buildTranscriptionBlob() {
  var n = audioChunks.length;
  if (n < MIN_CHUNKS_TO_SEND) return null;

  var windowChunks;
  if (n <= SERVER_WINDOW_SIZE) {
    windowChunks = audioChunks;
  } else {
    // Send header + last chunks for optimal context/speed balance
    windowChunks = [audioChunks[0]].concat(
      audioChunks.slice(-(SERVER_WINDOW_SIZE - 1)),
    );
  }

  var blob = new Blob(windowChunks, { type: "audio/webm" });
  if (blob.size < 2000) return null;

  return blob;
}

/**
 * POST the current sliding-window blob to /transcribe_chunk and update the
 * live transcription panel with the result.
 *
 * Guards:
 *   • transcriptionPending – only one request in-flight at a time.
 *   • MIN_CHUNKS_TO_SEND   – waits until there is enough audio context.
 *   • CHUNK_TIMEOUT_MS     – safety timer that releases the lock if the
 *     server never responds (network drop, Flask crash, etc.).
 */
function sendChunkForTranscription() {
  if (transcriptionPending) return;

  var blob = buildTranscriptionBlob();
  if (!blob) return;

  transcriptionPending = true;

  // Safety valve: if the request never resolves (server unreachable,
  // Flask crash, etc.) the lock would stick forever. Release it after
  // CHUNK_TIMEOUT_MS so the next chunk can still fire.
  chunkTimeoutId = setTimeout(function () {
    if (transcriptionPending) {
      transcriptionPending = false;
      console.warn(
        "[LexiStream] transcription request timed out — retrying next chunk",
      );
      setStatus("\u26A0 slow server\u2026", true);
    }
  }, CHUNK_TIMEOUT_MS);

  var formData = new FormData();
  formData.append("audio", blob, "live_chunk.webm");

  fetch("/transcribe_chunk", {
    method: "POST",
    body: formData,
    credentials: "same-origin",
  })
    .then(function (res) {
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    })
    .then(function (data) {
      clearTimeout(chunkTimeoutId);
      transcriptionPending = false;

      if (data.transcript && data.transcript.trim()) {
        lastBackendTranscript = data.transcript.trim();
        renderTranscriptTier2(lastBackendTranscript);
      }

      if (data.warning) {
        setStatus("\u26A0 " + data.warning, true);
      } else {
        setStatus("\u2699 server mode", false);
      }
    })
    .catch(function (err) {
      clearTimeout(chunkTimeoutId);
      transcriptionPending = false;
      console.warn("[LexiStream] /transcribe_chunk error:", err);
      setStatus("\u26A0 server error — retrying\u2026", true);
    });
}

/**
 * Update the UI with the backend transcription result.
 * 
 * Uses an intelligent merge to prevent text from 'resetting'
 * when using sliding audio windows.
 */
function renderTranscriptTier2(newWindowText) {
  if (!newWindowText || !newWindowText.trim()) return;

  if (transcriptPlaceholder) {
    transcriptPlaceholder.style.display = "none";
  }

  // Use the new window text to update our persistent transcript
  // We look for common words at the end of the existing text to merge smoothly.
  mergeTranscript(newWindowText);

  if (finalTranscriptEl) {
    finalTranscriptEl.textContent = finalTranscriptText + " ";
  }
  if (interimTranscriptEl) {
    interimTranscriptEl.innerHTML = "";
  }
  if (transcriptCursor) {
    transcriptCursor.classList.add("hidden");
  }

  updateWordCount(finalTranscriptText);
  scrollTranscriptToBottom();
}

/**
 * Merges new window text into the persistent finalTranscriptText.
 */
function mergeTranscript(newText) {
  if (!finalTranscriptText) {
    finalTranscriptText = newText;
    return;
  }

  const existingWords = finalTranscriptText.toLowerCase().split(/\s+/).filter(w => w.length > 0);
  const newWords = newText.toLowerCase().split(/\s+/).filter(w => w.length > 0);
  const originalNewWords = newText.split(/\s+/).filter(w => w.length > 0);

  // Find the longest overlap (suffix of existing matching prefix of new)
  let bestOverlap = 0;
  const maxSearch = Math.min(existingWords.length, newWords.length, 8); // Look back up to 8 words

  for (let i = 1; i <= maxSearch; i++) {
    const existingSuffix = existingWords.slice(-i).join(" ");
    const newPrefix = newWords.slice(0, i).join(" ");
    if (existingSuffix === newPrefix) {
      bestOverlap = i;
    }
  }

  // Append only the non-overlapping part
  const toAppend = originalNewWords.slice(bestOverlap).join(" ");
  if (toAppend) {
    finalTranscriptText = (finalTranscriptText.trim() + " " + toAppend).trim();
  }
}

/* ══════════════════════════════════════════════════════════════════════════════
   11. SHARED WORD-COUNT HELPER
   ══════════════════════════════════════════════════════════════════════════════ */

function updateWordCount(text) {
  if (!wordCountLabel) return;
  var n = countWords(text);
  wordCountLabel.innerHTML =
    '<i class="fas fa-font"></i>&nbsp;' + n + " word" + (n !== 1 ? "s" : "");
}

/* ══════════════════════════════════════════════════════════════════════════════
   12. LIVE TRANSCRIPTION  –  START / STOP
   ══════════════════════════════════════════════════════════════════════════════ */

function startLiveTranscription() {
  // Clear state
  finalTranscriptText = "";
  lastBackendTranscript = "";
  useBackendFallback = false;
  transcriptionPending = false;

  if (finalTranscriptEl) finalTranscriptEl.textContent = "";
  if (interimTranscriptEl) interimTranscriptEl.innerHTML = "";
  if (transcriptCursor) transcriptCursor.classList.add("hidden");
  if (transcriptPlaceholder) {
    transcriptPlaceholder.style.display = "";
    transcriptPlaceholder.textContent =
      "Start speaking \u2014 words will appear here in real time\u2026";
  }
  if (wordCountLabel) {
    wordCountLabel.innerHTML = '<i class="fas fa-font"></i>&nbsp;0 words';
  }
  setStatus("", false);

  // Show the panel
  if (liveTranscriptPanel) liveTranscriptPanel.style.display = "";
  if (liveTranscriptDot) liveTranscriptDot.classList.remove("paused");

  // Try tier-1 first (browser Web Speech API)
  if (SpeechRecognitionAPI) {
    setStatus("live", false);
    initRecognition();
    recognitionActive = true;
    try {
      recognition.start();
    } catch (e) {
      console.warn("[LexiStream] Could not start SpeechRecognition:", e);
      // Will fall back via onerror / onend naturally
    }
  } else {
    // Browser does not support the API at all – go straight to backend mode
    useBackendFallback = true;
    if (transcriptPlaceholder) {
      transcriptPlaceholder.textContent =
        "Keep speaking \u2014 first transcript appears after ~4 seconds of audio\u2026";
    }
    setStatus("\u2699 server mode", false);
  }
}

function stopLiveTranscription() {
  recognitionActive = false;

  // Cancel any in-flight transcription safety timer and release the lock
  if (chunkTimeoutId) {
    clearTimeout(chunkTimeoutId);
    chunkTimeoutId = null;
  }
  transcriptionPending = false;

  // Stop tier-1
  if (recognition) {
    try {
      recognition.stop();
    } catch (e) {
      /* already stopped */
    }
  }

  // Freeze the dot
  if (liveTranscriptDot) liveTranscriptDot.classList.add("paused");

  // Hide the cursor
  if (transcriptCursor) transcriptCursor.classList.add("hidden");

  // Clear leftover interim text
  if (interimTranscriptEl) interimTranscriptEl.innerHTML = "";

  // If nothing was transcribed at all, show a helpful note
  var hasText = finalTranscriptText.trim() || lastBackendTranscript.trim();
  if (!hasText) {
    if (transcriptPlaceholder) {
      transcriptPlaceholder.style.display = "";
      transcriptPlaceholder.textContent = "No speech detected.";
    }
  }

  setStatus("done", false);
}

/* ══════════════════════════════════════════════════════════════════════════════
   13. RESET UI TO IDLE STATE
   ══════════════════════════════════════════════════════════════════════════════ */

function resetUI() {
  // Timer / progress
  if (timerEl) {
    timerEl.textContent = "00:00";
    setStateClass(timerEl, "");
  }
  if (progressFill) {
    progressFill.style.width = "0%";
    setStateClass(progressFill, "");
  }
  if (timeLeftLabel) {
    timeLeftLabel.textContent = formatTime(LIMIT) + " remaining";
    setStateClass(timeLeftLabel, "");
  }

  // Status pill
  if (recordingStatus) {
    recordingStatus.innerHTML = '<i class="fas fa-circle"></i> Ready to record';
    recordingStatus.classList.remove("recording", "limit-hit");
  }

  // Playback player
  if (audioPlayback) {
    audioPlayback.style.display = "none";
    audioPlayback.src = "";
  }

  // Upload form
  if (recordForm) recordForm.style.display = "none";

  // Transcription panel
  if (liveTranscriptPanel) liveTranscriptPanel.style.display = "none";
  if (liveTranscriptDot) liveTranscriptDot.classList.remove("paused");
  if (transcriptPlaceholder) {
    transcriptPlaceholder.style.display = "";
    transcriptPlaceholder.textContent =
      "Start speaking \u2014 words will appear here in real time\u2026";
  }
  if (finalTranscriptEl) finalTranscriptEl.textContent = "";
  if (interimTranscriptEl) interimTranscriptEl.innerHTML = "";
  if (transcriptCursor) transcriptCursor.classList.add("hidden");
  if (wordCountLabel) {
    wordCountLabel.innerHTML = '<i class="fas fa-font"></i>&nbsp;0 words';
  }
  setStatus("", false);

  // Internal state
  finalTranscriptText = "";
  lastBackendTranscript = "";
  useBackendFallback = false;
  transcriptionPending = false;
  recognitionActive = false;
  if (chunkTimeoutId) {
    clearTimeout(chunkTimeoutId);
    chunkTimeoutId = null;
  }
}

/* ══════════════════════════════════════════════════════════════════════════════
   14. START RECORDING
   ══════════════════════════════════════════════════════════════════════════════ */

async function startRecording() {
  try {
    var stream = await navigator.mediaDevices.getUserMedia({ audio: true });

    // Use a timeslice so ondataavailable fires every CHUNK_MS milliseconds.
    // This gives the backend fallback a steady stream of growing blobs to
    // transcribe.  The final saved file is identical – we just concatenate
    // all chunks into a single Blob on stop.
    mediaRecorder = new MediaRecorder(stream);
    audioChunks = [];
    limitReached = false;
    duration = 0;

    // ── Collect audio chunks ─────────────────────────────────────────────
    mediaRecorder.ondataavailable = function (event) {
      if (!event.data || event.data.size === 0) return;

      audioChunks.push(event.data);

      // If the browser Speech API already failed and we are in backend mode,
      // fire a transcription request with the full blob assembled so far.
      if (useBackendFallback) {
        sendChunkForTranscription();
      }
    };

    // ── Build the final playback blob and show the save form ─────────────
    mediaRecorder.onstop = function () {
      // Finalize transcription display before saving
      if (useBackendFallback && lastBackendTranscript) {
        finalTranscriptText = lastBackendTranscript;
      }

      var audioBlob = new Blob(audioChunks, { type: "audio/webm" });
      var audioUrl = URL.createObjectURL(audioBlob);

      if (audioPlayback) {
        audioPlayback.src = audioUrl;
        audioPlayback.style.display = "block";
      }

      if (audioFileInput) {
        var file = new File([audioBlob], "recording_" + Date.now() + ".webm", {
          type: "audio/webm",
        });
        var dt = new DataTransfer();
        dt.items.add(file);
        audioFileInput.files = dt.files;
      }

      if (durationInput) {
        durationInput.value = Math.min(duration, LIMIT).toFixed(3);
      }

      if (transcriptInput) {
        transcriptInput.value = finalTranscriptText.trim();
      }

      // Release the microphone
      stream.getTracks().forEach(function (track) {
        track.stop();
      });

      if (recordForm) recordForm.style.display = "block";
    };

    // ── Start ────────────────────────────────────────────────────────────
    mediaRecorder.start(CHUNK_MS); // timesliced so chunks arrive regularly
    startTime = Date.now();

    if (startRecordBtn) startRecordBtn.disabled = true;
    if (stopRecordBtn) stopRecordBtn.disabled = false;

    if (recordingStatus) {
      recordingStatus.innerHTML = "&#9679; Recording&hellip;";
      recordingStatus.classList.remove("limit-hit");
      recordingStatus.classList.add("recording");
    }

    timerInterval = setInterval(updateTimer, 100);

    // ── Start live transcription alongside the recording ─────────────────
    startLiveTranscription();
  } catch (error) {
    console.error("[LexiStream] Microphone access error:", error);
    alert(
      "Could not access the microphone.\n\n" +
        "Please check that you have granted microphone permission in your " +
        "browser and try again.",
    );
  }
}

/* ══════════════════════════════════════════════════════════════════════════════
   15. STOP RECORDING
   ══════════════════════════════════════════════════════════════════════════════ */

/**
 * @param {boolean} [auto]  true when triggered automatically by the time limit.
 */
function stopRecording(auto) {
  if (!mediaRecorder || mediaRecorder.state === "inactive") return;

  mediaRecorder.stop(); // fires mediaRecorder.onstop above
  clearInterval(timerInterval);

  if (startRecordBtn) startRecordBtn.disabled = false;
  if (stopRecordBtn) stopRecordBtn.disabled = true;

  if (recordingStatus) {
    recordingStatus.classList.remove("recording");

    if (auto) {
      recordingStatus.classList.add("limit-hit");
      recordingStatus.innerHTML =
        '<i class="fas fa-stopwatch"></i> ' +
        "Time limit reached \u2014 recording stopped automatically";
    } else {
      recordingStatus.innerHTML =
        '<i class="fas fa-check-circle"></i> Recording complete';
    }
  }

  if (progressFill && auto) {
    progressFill.style.width = "100%";
    setStateClass(progressFill, "danger");
  }
  if (timerEl && auto) {
    setStateClass(timerEl, "danger");
    timerEl.textContent = formatTime(LIMIT);
  }
  if (timeLeftLabel && auto) {
    timeLeftLabel.textContent = "0:00 remaining";
    setStateClass(timeLeftLabel, "danger");
  }

  // Stop live transcription
  stopLiveTranscription();
}

/* ══════════════════════════════════════════════════════════════════════════════
   16. EVENT LISTENERS
   ══════════════════════════════════════════════════════════════════════════════ */

if (startRecordBtn) {
  startRecordBtn.addEventListener("click", function () {
    resetUI();
    startRecording();
  });
}

if (stopRecordBtn) {
  stopRecordBtn.addEventListener("click", function () {
    stopRecording(false);
  });
}
