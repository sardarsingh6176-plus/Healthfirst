# Healthfirst — Build for Bharat Round 2 Pitch Deck (Selectable Text Edition)

*(Export this document cleanly to PDF using Markdown-to-PDF, Google Docs, or Slides. All core metrics, tables, and plans are written as 100% selectable text — zero critical data is trapped inside images.)*

---

## 1: Healthfirst
**Voice-First Multilingual Clinical Triage & Doctor Handoff Assistant for Bharat**
* **Hackathon:** Build for Bharat — Round 2
* **Theme:** Healthcare Access
* **Core Promise:** Turn 20 seconds of spoken Indian-language symptoms into instant red-flag triage, safe home-care boundaries, and a clinic-ready Doctor Handoff Summary Card — running offline with zero API keys required.

---

## 2: The Problem — Why Bharat's First Mile of Care Fails
* **Severe Doctor Shortage:** India's rural Primary Health Centres (PHCs) face acute doctor shortages, resulting in rushed 2-to-3 minute consultations where messy patient histories get missed.
* **Language & Form Fatigue:** Over 80% of digital symptom checkers are English-only and require tapping through 15–25 multi-screen medical forms — locking out first-time smartphone users and elderly patients.
* **Dangerous Self-Medication & Delayed ER Visits:** Without trusted vernacular triage, patients either delay life-saving emergency visits (chest pain, pediatric dehydration) or buy unprescribed antibiotics and dangerous NSAIDs (e.g., ibuprofen during dengue fever) over the counter.
* **Unstructured Telemedicine Intake:** Patients arriving on eSanjeevani or at local clinics struggle to recall exact symptom timelines, leading to repeat visits and miscommunication.

---

## 3: The Solution — Healthfirst's 45-Second Voice Flow
Healthfirst adapts the best clinical UX patterns from Ada Health, eSanjeevani, and Tata 1mg into one zero-friction voice workflow:
1. **Single-Tap Multilingual Voice Intake:** Supports 7 major Indian languages (`en-IN`, `hi-IN`, `te-IN`, `ta-IN`, `bn-IN`, `mr-IN`, `kn-IN`) plus real-world code-mixed speech (Hinglish, Tenglish, Tanglish).
2. **Instant Safety-First Red-Flag Triage (<10 ms):** Deterministic clinical engine classifies every case into three clear tiers:
   * **IMMEDIATE_EMERGENCY (Red):** Call 108 / 112 immediately (cardiac, respiratory, neuro, severe bleeding, pediatric dehydration, maternal risk).
   * **DOCTOR_WITHIN_24H (Amber):** Visit PHC / Clinic / eSanjeevani (dengue cluster, fever >= 3 days, high-risk groups).
   * **SELF_CARE_MONITOR (Green):** Safe Indian home care (ORS, saline gargles, temperature tracking).
3. **Strict "What NOT to Do" Guardrails:** Explicitly blocks common lethal mistakes in India (NSAIDs in suspected dengue, OTC antibiotics for viral colds).
4. **Clinic-Ready Doctor Handoff Card + Voice Read-Aloud:** Auto-extracts Chief Complaint, Symptoms, Duration, Severity, Risk Group, Red Flags, and Doctor Questions — playable aloud via Speech Synthesis and exportable as a 1-click Clinic Slip.

---

## 4: Product Architecture — Built for Real Indian Connectivity
* **Single-Origin Dockerized Stack:** Python 3.11 + FastAPI serving both REST API (`/api/triage`, `/api/health`, `/api/samples`) and zero-CDN HTML/CSS/JS frontend on port `8000`.
* **Deterministic Clinical Core (Zero Hallucination Risk):** Red-flag emergency rules execute locally in Python (`app/clinical_engine.py` & `app/lexicon.py`), guaranteeing that an LLM hallucination or API outage can never downgrade a heart attack or pediatric dehydration case.
* **Graceful Optional AI Layer:** When an external LLM key (`GEMINI_API_KEY` or `OPENAI_API_KEY`) is provided, it only refines plain-language empathy phrasing — never overriding clinical urgency. When unset, the app displays `"Key not set — running in built-in offline clinical mode"` with HTTP 200.

---

## 5: Addressable Market in India (Who It Is For)
* **Total Addressable Market (TAM):** India's **900M+ internet users** and **500M+ vernacular voice-first smartphone users** across Tier-2, Tier-3, and rural districts seeking first-line primary care guidance.
* **Serviceable Available Market (SAM):**
  * **300M+ teleconsultations** already delivered via India's national **eSanjeevani** telemedicine platform.
  * **160,000+ Ayushman Arogya Mandirs** (Primary Health Centres and Health & Wellness Centres).
  * **1,000,000+ ASHA (Accredited Social Health Activist) workers** conducting household triage in regional languages every day.
* **Serviceable Obtainable Market (SOM — Year 1 Target):**
  * **100,000 active monthly triage checks** across university student hostels, 25 partner Telangana/UP PHCs, and 500 assisted ASHA worker pilots.

---

## 6: Primary User Personas
1. **Primary Patient (Semi-Urban / Rural Household):** Speaks Hindi, Telugu, or Tamil; prefers speaking over typing; needs fast clarity on whether to call 108, visit a PHC tomorrow, or manage safely at home.
2. **Assisted Health Worker (ASHA / ANM):** Visits 20–30 households daily; uses Healthfirst voice capture to generate instant English/structured Doctor Handoff Cards to forward to PHC medical officers.
3. **Campus & Hostel Students:** Living away from family in cities like Hyderabad; uses Healthfirst at night for instant fever/dengue/dehydration triage before visiting the campus infirmary.

---

## 7: Third-Party Dependencies & Risk Analysis
Every dependency, cost exposure, and failure fallback is explicitly engineered:

| Dependency | Role in Product | Estimated Cost (per 1,000 Consultations) | Availability / Latency / Connectivity Risk | Built-In Mitigation Strategy |
| :--- | :--- | :--- | :--- | :--- |
| **Browser Web Speech API (`SpeechRecognition` & `speechSynthesis`)** | Zero-cost live voice capture and audio read-aloud in Chrome/Android | **$0.00** (Free browser native) | Requires Chrome/Edge/Safari and active internet for browser ASR; unavailable on Firefox/headless browsers | Automatic `ERROR_FALLBACK` state exposes instant 1-Click Sample Voice Scenarios + accessible text fallback so clinical triage never blocks. |
| **Optional Cloud LLMs (Google Gemini 2.0 Flash / OpenAI GPT-4o-mini)** | Optional empathetic phrasing refinement | **$0.15 – $0.45** per 1,000 calls (optional) | API rate limits, key expiry, cost spikes at scale, or latency timeouts on 3G networks | 100% optional. Core triage runs on our **$0-cost offline deterministic Python engine (<10ms)**. Strict 6-second timeout falls back automatically without HTTP 500 errors. |
| **Round 3 Vernacular ASR (Bhashini / AI4Bharat IndicWhisper)** | High-accuracy noisy rural dialect speech-to-text | **$0.00** (Bhashini govt API / self-hosted open weights) | Government API quota throttling or GPU hosting costs for self-hosted Whisper | Hybrid routing: browser Web Speech API as zero-cost default, Bhashini API as primary Indic upgrade, quantized local Whisper fallback for offline PHC kiosks. |
| **Docker & FastAPI Runtime** | Portable container hosting | **~$5–$12/month** single VPS (handles >100k deterministic triages/month) | Server downtime on low-cost hosting | Stateless architecture enables instant horizontal replication on Render, Railway, or on-premise hospital PCs. |

---

## 8: Why Deterministic Core + Optional AI Wins on Unit Economics
* **Zero API Burn Per User:** Pure LLM healthcare wrappers lose money on every free rural user and break when API credits expire. Healthfirst's deterministic clinical engine handles 100% of core symptom extraction and red-flag escalation at **$0.00 marginal API cost**.
* **Zero Hallucination Liability:** Clinical red flags (chest pain, pediatric dehydration, dengue NSAID warnings) are auditable, unit-tested Python rules verified by `pytest` — never left to probabilistic token generation.

---

## 9: Go-To-Market & Launch Plan (Phased Rollout)
* **Phase 1 — Campus & Local Clinic Pilot (Months 1–2):**
  * Launch zero-install PWA link across university hostels and local clinics in Hyderabad (Deshmukhi / Vanasthalipuram corridor) and Mathura.
  * Target: 2,500 real voice triage sessions to expand vernacular slang coverage across Telugu, Hindi, and English.
* **Phase 2 — ASHA Worker & PHC Assisted Kits (Months 3–6):**
  * Partner with 10–25 Primary Health Centres and NGOs running rural maternal/pediatric health camps.
  * Provide offline-first Android shortcut + 1-click WhatsApp sharing of the Doctor Handoff Card directly to PHC medical officers.
* **Phase 3 — National Digital Public Infrastructure Scale (Months 6–12):**
  * Integrate with **Bhashini** for 22 scheduled Indian languages.
  * Align Doctor Handoff Card JSON schema with **ABDM (Ayushman Bharat Digital Mission)** and **eSanjeevani** pre-consultation intake queues.

---

## 10: Round 2 Prototype Verification & Round 3 Roadmap
* **Built & Verified Today (Round 2):**
  * 100% working voice-first web app in 7 Indian languages.
  * Passes `docker compose up` with zero `.env` file and zero API keys.
  * 7 automated `pytest` clinical safety tests passing (Hindi Cardiac ER, Telugu Pediatric Dehydration, Tamil Dengue NSAID Guard, English Self-Care, Zero-Key Fallback).
* **Next in Round 3 (Campus Finale — 13 Dec):**
  * Live Bhashini voice-to-voice vernacular audio pipeline.
  * WhatsApp voice-note bot connector for zero-app rural adoption.
  * Bilingual printed QR clinic slips for instant doctor scan-and-import.