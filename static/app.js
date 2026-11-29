(() => {
  "use strict";

  // Exact 5-State Machine: IDLE | LISTENING | PROCESSING | RESULT | ERROR_FALLBACK
  let appState = "IDLE";
  let selectedLanguage = "en-IN";
  let optionalKeyConfigured = false;
  let lastTriageData = null;
  let recognition = null;
  let simulationTimer = null;

  const SpeechRecognitionAPI =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

  // DOM References
  const elMicBtn = document.getElementById("mic-button");
  const elMicPulse = document.getElementById("mic-pulse-ring");
  const elMicStatus = document.getElementById("mic-status-label");
  const elWaveform = document.getElementById("waveform");
  const elFallbackBanner = document.getElementById("fallback-banner");
  const elTranscript = document.getElementById("transcript-input");
  const elStateBadge = document.getElementById("state-badge");
  const elAnalyzeBtn = document.getElementById("analyze-btn");
  const elClearBtn = document.getElementById("clear-btn");
  const elSamplesGrid = document.getElementById("samples-grid");
  const elProcessing = document.getElementById("processing-panel");
  const elResults = document.getElementById("results-section");
  const elOptionalToggle = document.getElementById("optional-ai-toggle");
  const elOptionalKeyBanner = document.getElementById("optional-key-banner");
  const elOptionalKeyBannerText = document.getElementById("optional-key-banner-text");
  const elEngineHealthText = document.getElementById("engine-health-text");
  const elToast = document.getElementById("toast");

  function showToast(message) {
    elToast.textContent = message;
    elToast.classList.remove("hidden");
    setTimeout(() => {
      elToast.classList.add("hidden");
    }, 2600);
  }

  function setAppState(nextState, customStatusText) {
    appState = nextState;
    elStateBadge.textContent = `STATE: ${nextState}`;

    elMicBtn.classList.remove("state-idle", "state-listening", "state-processing");
    elMicPulse.classList.remove("listening");
    elWaveform.classList.add("hidden");
    elProcessing.classList.add("hidden");
    elMicBtn.disabled = false;

    if (nextState === "IDLE") {
      elMicBtn.classList.add("state-idle");
      elMicStatus.textContent =
        customStatusText ||
        "Tap & speak your symptoms in English, Hindi, Telugu, Tamil, Bengali, Marathi, or Kannada";
    } else if (nextState === "LISTENING") {
      elMicBtn.classList.add("state-listening");
      elMicPulse.classList.add("listening");
      elWaveform.classList.remove("hidden");
      elFallbackBanner.classList.add("hidden");
      elMicStatus.textContent = customStatusText || "Listening... Tap to Stop & Analyze";
    } else if (nextState === "PROCESSING") {
      elMicBtn.classList.add("state-processing");
      elMicBtn.disabled = true;
      elProcessing.classList.remove("hidden");
      elResults.classList.add("hidden");
      elMicStatus.textContent = "Running local clinical red-flag & triage analysis...";
    } else if (nextState === "RESULT") {
      elMicBtn.classList.add("state-idle");
      elResults.classList.remove("hidden");
      elMicStatus.textContent =
        customStatusText || "Triage complete. Tap microphone to run another voice check.";
    } else if (nextState === "ERROR_FALLBACK") {
      elMicBtn.classList.add("state-idle");
      elFallbackBanner.classList.remove("hidden");
      elMicStatus.textContent =
        customStatusText ||
        "Microphone unavailable — click any Sample Voice Scenario or type symptoms below.";
    }
  }

  function setLanguage(langCode) {
    selectedLanguage = langCode;
    document.querySelectorAll(".lang-pill").forEach((btn) => {
      const isActive = btn.dataset.lang === langCode;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    });
  }

  function updateOptionalKeyBanner() {
    if (elOptionalToggle.checked) {
      elOptionalKeyBanner.classList.remove("hidden");
      elOptionalKeyBannerText.textContent = optionalKeyConfigured
        ? "Optional AI key detected — enhanced phrasing enabled (deterministic safety guard active)"
        : "Key not set — running in built-in offline clinical mode";
    } else {
      elOptionalKeyBanner.classList.add("hidden");
    }
  }

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      const data = await res.json();
      optionalKeyConfigured = Boolean(data.optional_ai_key_configured);
      elEngineHealthText.textContent = `Offline Clinical Engine Active (${data.supported_languages_count} Languages)`;
      updateOptionalKeyBanner();
    } catch (_err) {
      elEngineHealthText.textContent = "Local Clinical Server Connecting...";
    }
  }

  async function fetchSamples() {
    try {
      const res = await fetch("/api/samples");
      const samples = await res.json();
      elSamplesGrid.innerHTML = "";
      samples.forEach((sample) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sample-chip";
        btn.innerHTML = `
          <div class="sample-chip-top">
            <span class="sample-tag tag-${sample.urgency_preview}">${sample.tag}</span>
            <span class="sample-lang">${sample.language_label}</span>
          </div>
          <span class="sample-title">${sample.title}</span>
        `;
        btn.addEventListener("click", () => runSimulatedVoiceSample(sample));
        elSamplesGrid.appendChild(btn);
      });
    } catch (_err) {
      elSamplesGrid.innerHTML = "<p>Unable to load sample scenarios.</p>";
    }
  }

  function stopVoiceSession() {
    if (simulationTimer) {
      clearInterval(simulationTimer);
      simulationTimer = null;
    }
    if (recognition) {
      try {
        recognition.stop();
      } catch (_err) {}
    }
  }

  function runSimulatedVoiceSample(sample) {
    stopVoiceSession();
    setLanguage(sample.language);
    setAppState("LISTENING", `Simulating ${sample.language_label} voice input...`);
    elTranscript.value = "";

    const words = sample.transcript.split(" ");
    let idx = 0;
    simulationTimer = setInterval(() => {
      if (idx < words.length) {
        elTranscript.value += (idx === 0 ? "" : " ") + words[idx];
        idx += 1;
      } else {
        clearInterval(simulationTimer);
        simulationTimer = null;
        submitTriage(sample.transcript);
      }
    }, 45);
  }

  function startLiveVoiceCapture() {
    if (!SpeechRecognitionAPI) {
      setAppState("ERROR_FALLBACK");
      elTranscript.focus();
      return;
    }

    stopVoiceSession();
    recognition = new SpeechRecognitionAPI();
    recognition.lang = selectedLanguage;
    recognition.continuous = false;
    recognition.interimResults = true;

    let finalText = "";

    recognition.onstart = () => {
      elTranscript.value = "";
      setAppState("LISTENING", "Listening... Speak clearly now. Tap again to stop & analyze.");
    };

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalText += chunk + " ";
        } else {
          interim += chunk;
        }
      }
      elTranscript.value = (finalText + interim).trim();
    };

    recognition.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setAppState("ERROR_FALLBACK");
      } else if (elTranscript.value.trim().length >= 3) {
        submitTriage(elTranscript.value.trim());
      } else {
        setAppState("ERROR_FALLBACK", "Could not capture audio — try a Sample Voice Scenario or type below.");
      }
    };

    recognition.onend = () => {
      if (appState === "LISTENING") {
        const spoken = elTranscript.value.trim();
        if (spoken.length >= 3) {
          submitTriage(spoken);
        } else {
          setAppState("IDLE", "No speech detected. Tap the microphone to try again.");
        }
      }
    };

    try {
      recognition.start();
    } catch (_err) {
      setAppState("ERROR_FALLBACK");
    }
  }

  async function submitTriage(transcriptText) {
    const cleanText = (transcriptText || elTranscript.value || "").trim();
    if (cleanText.length < 3) {
      showToast("Please speak or enter at least a few words describing your symptoms.");
      return;
    }

    setAppState("PROCESSING");

    try {
      const response = await fetch("/api/triage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          transcript: cleanText,
          language: selectedLanguage,
          use_optional_ai: elOptionalToggle.checked,
        }),
      });

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }

      const data = await response.json();
      lastTriageData = data;
      renderTriageResult(data);
      setAppState("RESULT");
      elResults.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      setAppState("ERROR_FALLBACK", `Analysis error: ${err.message}. Please retry.`);
    }
  }

  function populateList(elementId, items) {
    const ul = document.getElementById(elementId);
    ul.innerHTML = "";
    items.forEach((text) => {
      const li = document.createElement("li");
      li.textContent = text;
      ul.appendChild(li);
    });
  }

  function renderTriageResult(data) {
    const banner = document.getElementById("urgency-banner");
    banner.className = `urgency-banner urgency-${data.urgency_color}`;

    document.getElementById("urgency-tier-pill").textContent = data.urgency_level;
    document.getElementById("triage-id-label").textContent = data.triage_id;
    document.getElementById("latency-label").textContent = `${data.processing_time_ms} ms`;
    document.getElementById("result-engine-badge").textContent = data.engine_mode;
    document.getElementById("urgency-heading").textContent = data.urgency_label;
    document.getElementById("patient-summary").textContent = data.patient_summary;
    document.getElementById("result-optional-status").textContent = data.optional_ai_status;

    populateList("next-steps-list", data.next_steps);
    populateList("home-care-list", data.safe_home_care);
    populateList("what-not-list", data.what_not_to_do);

    document.getElementById("helpline-ambulance").textContent = data.emergency_helplines.ambulance;
    document.getElementById("helpline-national").textContent = data.emergency_helplines.national_emergency;
    document.getElementById("helpline-tele").textContent = "eSanjeevani";

    const card = data.doctor_handoff_card;
    document.getElementById("handoff-complaint").textContent = card.chief_complaint;
    document.getElementById("handoff-duration").textContent = card.duration;
    document.getElementById("handoff-severity").textContent = card.severity;
    document.getElementById("handoff-risk").textContent = card.patient_risk_group;
    document.getElementById("handoff-lang").textContent = data.detected_language;
    document.getElementById("handoff-quote").textContent = `"${card.raw_patient_quote}"`;
    document.getElementById("medical-disclaimer").textContent = data.medical_disclaimer;

    const symptomsContainer = document.getElementById("handoff-symptoms");
    symptomsContainer.innerHTML = "";
    card.extracted_symptoms.forEach((sym) => {
      const chip = document.createElement("span");
      chip.className = "symptom-chip";
      chip.textContent = sym;
      symptomsContainer.appendChild(chip);
    });

    populateList("handoff-red-flags", card.red_flags_triggered);
    populateList("handoff-questions", card.suggested_questions_for_doctor);
  }

  function speakResultAloud() {
    if (!lastTriageData) return;
    if (!("speechSynthesis" in window)) {
      showToast("Voice read-aloud is not supported in this browser.");
      return;
    }
    window.speechSynthesis.cancel();
    const message = `${lastTriageData.urgency_label}. ${lastTriageData.patient_summary} First step: ${lastTriageData.next_steps[0] || ""}`;
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.lang = "en-IN";
    utterance.rate = 0.96;
    window.speechSynthesis.speak(utterance);
    showToast("Reading triage guidance aloud...");
  }

  function formatHandoffPlainText(data) {
    const c = data.doctor_handoff_card;
    return [
      `HEALTHFIRST — DOCTOR HANDOFF SUMMARY CARD (${data.triage_id})`,
      `========================================================`,
      `Urgency Tier: ${data.urgency_level} (${data.urgency_label})`,
      `Chief Complaint: ${c.chief_complaint}`,
      `Extracted Symptoms: ${c.extracted_symptoms.join(", ")}`,
      `Duration: ${c.duration} | Severity: ${c.severity} | Risk Group: ${c.patient_risk_group}`,
      `Language Spoken: ${data.detected_language}`,
      ``,
      `Red Flags Evaluated:`,
      ...c.red_flags_triggered.map((r) => `- ${r}`),
      ``,
      `Next Steps:`,
      ...data.next_steps.map((s) => `- ${s}`),
      ``,
      `What NOT to Do:`,
      ...data.what_not_to_do.map((w) => `- ${w}`),
      ``,
      `Questions for Doctor:`,
      ...c.suggested_questions_for_doctor.map((q) => `- ${q}`),
      ``,
      `Original Patient Quote: "${c.raw_patient_quote}"`,
      ``,
      `Disclaimer: ${data.medical_disclaimer}`,
    ].join("\n");
  }

  async function copyHandoffSummary() {
    if (!lastTriageData) return;
    const text = formatHandoffPlainText(lastTriageData);
    try {
      await navigator.clipboard.writeText(text);
      showToast("Doctor Handoff Summary copied to clipboard!");
    } catch (_err) {
      showToast("Clipboard blocked — use Download Clinic Slip instead.");
    }
  }

  function downloadClinicSlip() {
    if (!lastTriageData) return;
    const text = formatHandoffPlainText(lastTriageData);
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `Healthfirst_Clinic_Slip_${lastTriageData.triage_id}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast("Downloaded printable clinic handoff slip!");
  }

  // Event Listeners
  document.querySelectorAll(".lang-pill").forEach((btn) => {
    btn.addEventListener("click", () => setLanguage(btn.dataset.lang));
  });

  elMicBtn.addEventListener("click", () => {
    if (appState === "LISTENING") {
      stopVoiceSession();
      const spoken = elTranscript.value.trim();
      if (spoken.length >= 3) {
        submitTriage(spoken);
      } else {
        setAppState("IDLE");
      }
    } else if (appState !== "PROCESSING") {
      startLiveVoiceCapture();
    }
  });

  elAnalyzeBtn.addEventListener("click", () => submitTriage(elTranscript.value));

  elClearBtn.addEventListener("click", () => {
    stopVoiceSession();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    elTranscript.value = "";
    elResults.classList.add("hidden");
    setAppState("IDLE");
  });

  elOptionalToggle.addEventListener("change", updateOptionalKeyBanner);

  document.getElementById("read-aloud-btn").addEventListener("click", speakResultAloud);
  document.getElementById("copy-handoff-btn").addEventListener("click", copyHandoffSummary);
  document.getElementById("download-slip-btn").addEventListener("click", downloadClinicSlip);
  document.getElementById("new-check-btn").addEventListener("click", () => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    elTranscript.value = "";
    elResults.classList.add("hidden");
    setAppState("IDLE");
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  // Boot
  fetchHealth();
  fetchSamples();
  setAppState("IDLE");
})();