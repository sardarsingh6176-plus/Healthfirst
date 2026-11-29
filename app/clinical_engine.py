import re
import time
import uuid
from typing import List, Tuple

from app.lexicon import (
    MILD_KEYWORDS,
    RISK_GROUP_KEYWORDS,
    SEVERE_KEYWORDS,
    STIFF_NECK_KEYWORDS,
    SYMPTOM_DISPLAY_NAMES,
    SYMPTOM_LEXICON,
)
from app.models import DoctorHandoffCard, RiskGroup, TriageResponse, UrgencyColor, UrgencyLevel

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "chhe": 6, "saat": 7,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5,
    "okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "nalugu": 4, "aidu": 5,
    "onnu": 1, "rendu": 2, "moonu": 3, "naalu": 4, "anju": 5,
}


def _keyword_matches(text_lower: str, keyword: str) -> bool:
    kw = keyword.lower().strip()
    if not kw:
        return False
    # Use word boundaries for ASCII/Latin phrases to avoid false substring hits.
    if kw.isascii():
        pattern = r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])"
        return re.search(pattern, text_lower) is not None
    # Direct substring match for Indic Unicode scripts (Devanagari/Telugu/Tamil/etc.).
    return kw in text_lower


def extract_symptoms(text_lower: str) -> List[str]:
    found: List[str] = []
    for code, keywords in SYMPTOM_LEXICON.items():
        if any(_keyword_matches(text_lower, kw) for kw in keywords):
            found.append(code)
    return found


def extract_duration(text_lower: str) -> Tuple[str, float]:
    """Returns (human_readable_duration, approximate_days)."""
    # Numeric regex: e.g. "3 days", "4 din", "48 hours", "2 weeks", "3 rojulu", "4 naal"
    unit_map = [
        (r"(hours?|hrs?|ghante|ghanton|gantalu|mani|घंटे)", "hours", 1.0 / 24.0),
        (r"(days?|din|dinon|rojulu|roju|naal|naatkal|dinam|दिन|రోజులు|நாட்கள்)", "days", 1.0),
        (r"(weeks?|hafte|hafton|varalu|vaaram|हफ्ते)", "weeks", 7.0),
    ]

    for unit_pattern, unit_label, multiplier in unit_map:
        m_num = re.search(r"(\d+)\s*(?:se\s+|ah\s+)?(?:\+)?\s*" + unit_pattern, text_lower)
        if m_num:
            val = int(m_num.group(1))
            singular = unit_label[:-1] if val == 1 else unit_label
            return f"{val} {singular}", round(val * multiplier, 2)

        for word, val in NUMBER_WORDS.items():
            if word.isascii():
                pat = r"(?<![a-z0-9])" + re.escape(word) + r"\s+" + unit_pattern
            else:
                pat = re.escape(word) + r"\s+" + unit_pattern
            if re.search(pat, text_lower):
                singular = unit_label[:-1] if val == 1 else unit_label
                return f"{val} {singular}", round(val * multiplier, 2)

    if any(k in text_lower for k in ["yesterday", "kal se", "ninna", "nethu", "कल से", "నిన్న"]):
        return "Since yesterday (~1 day)", 1.0
    if any(k in text_lower for k in ["today", "aaj", "abhi", "ivala", "indru", "आज", "अभी"]):
        return "Started today (<24 hours)", 0.5

    return "Not explicitly stated", 0.0


def extract_severity(text_lower: str, symptoms: List[str]) -> str:
    if any(_keyword_matches(text_lower, kw) for kw in SEVERE_KEYWORDS):
        return "Severe"
    if any(s in symptoms for s in ["chest_pain", "breathing_difficulty", "severe_bleeding", "neuro_red_flag"]):
        return "Severe"
    if any(_keyword_matches(text_lower, kw) for kw in MILD_KEYWORDS):
        return "Mild"
    return "Moderate"


def extract_risk_group(text_lower: str) -> RiskGroup:
    for group in ("Pediatric", "Maternal", "Elderly"):
        if any(_keyword_matches(text_lower, kw) for kw in RISK_GROUP_KEYWORDS[group]):
            return group  # type: ignore[return-value]
    return "General Adult"


def run_deterministic_triage(transcript: str, language: str) -> TriageResponse:
    start_ns = time.perf_counter_ns()
    clean_text = transcript.strip()
    text_lower = clean_text.lower()

    symptoms = extract_symptoms(text_lower)
    duration_label, duration_days = extract_duration(text_lower)
    severity = extract_severity(text_lower, symptoms)
    risk_group = extract_risk_group(text_lower)
    has_stiff_neck = any(_keyword_matches(text_lower, kw) for kw in STIFF_NECK_KEYWORDS)

    # ------------------------------------------------------------------
    # STRICT RED-FLAG ESCALATION MATRIX (SAFETY-FIRST OVERRIDE)
    # ------------------------------------------------------------------
    red_flags: List[str] = []

    if "chest_pain" in symptoms:
        if "sweating_autonomic" in symptoms or "breathing_difficulty" in symptoms:
            red_flags.append("Chest pain with autonomic/breathing warning signs (acute cardiac or pulmonary risk)")
        else:
            red_flags.append("Acute chest pain or tightness requires immediate emergency rule-out")

    if "breathing_difficulty" in symptoms:
        red_flags.append("Shortness of breath / respiratory distress")

    if "severe_bleeding" in symptoms:
        red_flags.append("Severe or abnormal bleeding")

    if "neuro_red_flag" in symptoms:
        red_flags.append("Neurological emergency sign (fainting, seizure, or altered consciousness)")

    if "fever" in symptoms and ("headache_stiff_neck" in symptoms and (has_stiff_neck or severity == "Severe")):
        red_flags.append("Fever combined with severe headache/neck stiffness (meningitis rule-out required)")

    if risk_group == "Pediatric" and "dehydration_diarrhea" in symptoms and (
        severity == "Severe"
        or any(k in text_lower for k in ["no urine", "not passing urine", "mootram ravatam ledu", "peshab nahi", "lethargic", "not drinking", "neellu tagadam ledu"])
    ):
        red_flags.append("Pediatric acute dehydration warning (child unable to retain fluids / low urine output)")

    if risk_group == "Maternal" and ("severe_bleeding" in symptoms or "abdominal_pain" in symptoms):
        red_flags.append("Maternal emergency warning (pregnancy with bleeding or abdominal pain)")

    # Determine Urgency Level
    urgency_level: UrgencyLevel
    urgency_color: UrgencyColor
    urgency_label: str

    if red_flags:
        urgency_level = "IMMEDIATE_EMERGENCY"
        urgency_color = "red"
        urgency_label = "Immediate Emergency — Call 108 / Visit ER Now"
        confidence = 95
    elif (
        "dengue_warning" in symptoms
        or ("fever" in symptoms and duration_days >= 3.0)
        or "dehydration_diarrhea" in symptoms
        or ("abdominal_pain" in symptoms and severity == "Severe")
        or (risk_group != "General Adult" and any(s in symptoms for s in ["fever", "cough_cold", "abdominal_pain", "dehydration_diarrhea"]))
    ):
        urgency_level = "DOCTOR_WITHIN_24H"
        urgency_color = "amber"
        urgency_label = "Doctor Visit Within 24 Hours — Clinic / PHC / eSanjeevani"
        confidence = 90
    else:
        urgency_level = "SELF_CARE_MONITOR"
        urgency_color = "green"
        urgency_label = "Safe Home Self-Care & Symptom Monitoring"
        confidence = 86 if symptoms else 74

    # Human-readable extracted symptoms
    display_symptoms = [SYMPTOM_DISPLAY_NAMES[s] for s in symptoms] if symptoms else ["General Non-Specific Discomfort"]
    chief_complaint = " + ".join(display_symptoms[:3])

    # Build Tailored Summary, Next Steps, Safe Home Care, What NOT To Do, Doctor Questions
    if urgency_level == "IMMEDIATE_EMERGENCY":
        patient_summary = (
            f"High-priority emergency warning signs were detected ({'; '.join(red_flags[:2])}). "
            "Do not wait at home — call 108/112 or go to the nearest emergency hospital immediately."
        )
        next_steps = [
            "Call India Emergency Ambulance 108 or National Emergency 112 immediately.",
            "Keep the patient seated or resting calmly while transport arrives; do not let them drive themselves.",
            "Show the Doctor Handoff Summary Card below directly at the emergency triage desk to save critical minutes.",
        ]
        safe_home_care = [
            "Loosen tight clothing and keep the room well-ventilated while waiting for emergency transport.",
            "If this is a conscious child with diarrhea/vomiting en route to the hospital, offer small frequent sips of WHO ORS.",
            "Keep existing prescription lists, blood pressure/diabetes history, and Aadhaar/ABHA ID handy.",
        ]
        what_not_to_do = [
            "Do NOT wait overnight hoping chest pain, breathlessness, or severe pediatric dehydration will resolve on its own.",
            "Do NOT give random over-the-counter painkillers, sedatives, or leftover antibiotics before emergency evaluation.",
            "Do NOT force food or water if the patient is drowsy, fainting, or having trouble breathing.",
        ]
        questions_for_doctor = [
            "Which emergency tests (ECG, oxygen saturation, blood panel, IV fluids) are needed right now?",
            "Could these symptoms indicate a cardiac, respiratory, or severe acute infection event?",
            "What immediate stabilization steps should family members take during transfer?",
        ]

    elif urgency_level == "DOCTOR_WITHIN_24H":
        if "dengue_warning" in symptoms:
            patient_summary = (
                "Your symptoms match a fever and body/eye-pain cluster commonly seen in dengue or viral hemorrhagic illnesses in India. "
                "You need a doctor consultation and blood test (CBC/Platelet & NS1) within 24 hours."
            )
        elif "fever" in symptoms and duration_days >= 3.0:
            patient_summary = (
                f"Persistent fever lasting {duration_label} requires medical evaluation to rule out dengue, typhoid, malaria, or bacterial infection. "
                "Visit your nearest Primary Health Centre (PHC), clinic, or eSanjeevani within 24 hours."
            )
        else:
            patient_summary = (
                f"Your symptoms ({chief_complaint}) for a {risk_group.lower()} patient warrant timely medical review within 24 hours. "
                "Book a clinic visit or use free government telemedicine on eSanjeevani today."
            )

        next_steps = [
            "Consult a qualified doctor at your nearest PHC, local clinic, or free eSanjeevani teleconsultation within 24 hours.",
            "Ask the doctor whether diagnostic tests (CBC/platelet count, malaria/dengue NS1, or stool/urine evaluation) are required.",
            "Go to an Emergency Room immediately if breathlessness, fainting, severe vomiting, or bleeding develops.",
        ]
        safe_home_care = [
            "Stay hydrated with WHO-approved ORS packets, clean boiled water, coconut water, or light dal/rice kanji.",
            "Track temperature every 4–6 hours and note urine output frequency to share with the doctor.",
            "Rest completely in a cool, mosquito-protected room (use mosquito net/repellent if fever is present).",
        ]
        what_not_to_do = [
            "Do NOT take ibuprofen, aspirin, diclofenac, or combiflam-type NSAID painkillers if dengue or high fever is suspected (they increase bleeding risk).",
            "Do NOT self-medicate with leftover antibiotics (like azithromycin or amoxicillin) without a doctor's prescription.",
            "Do NOT ignore warning signs like persistent vomiting, severe stomach pain, or dizziness.",
        ]
        questions_for_doctor = [
            "Do I need a CBC/platelet blood test or dengue/malaria/typhoid screening today?",
            "Which fever medicine and exact dosage are safe for my condition?",
            "What exact warning signs mean I must go to an emergency room immediately?",
        ]

    else:
        patient_summary = (
            f"No immediate emergency red flags were detected for your reported symptoms ({chief_complaint}). "
            "Safe home care and close monitoring over the next 24–48 hours are appropriate unless symptoms worsen."
        )
        next_steps = [
            "Monitor symptoms for the next 24–48 hours and log any rise in fever or new discomfort.",
            "If symptoms do not improve after 48 hours or worsen, consult a doctor via your local clinic or eSanjeevani.",
            "Seek immediate emergency care (108/112) if chest pain, breathing difficulty, or confusion ever appears.",
        ]
        safe_home_care = [
            "Drink warm fluids (warm water, ginger-tulsi tea, clear soup) and rest adequately.",
            "Use warm saline salt-water gargles 2–3 times daily for sore throat relief and steam inhalation for nasal congestion.",
            "Maintain hand hygiene and wear a mask around elderly or infant family members.",
        ]
        what_not_to_do = [
            "Do NOT buy or consume antibiotics from a pharmacy without a valid doctor's prescription (viral colds do not respond to antibiotics).",
            "Do NOT exceed safe daily doses of over-the-counter cold combination syrups containing duplicate paracetamol.",
            "Do NOT ignore persistent fever lasting longer than 2–3 days.",
        ]
        questions_for_doctor = [
            "If this does not clear up in 48 hours, what follow-up exam should I schedule?",
            "Are any simple symptom-relief medicines safe alongside my regular health conditions?",
        ]

    handoff_card = DoctorHandoffCard(
        chief_complaint=chief_complaint,
        extracted_symptoms=display_symptoms,
        duration=duration_label,
        severity=severity,
        patient_risk_group=risk_group,
        red_flags_triggered=red_flags if red_flags else ["None detected in initial voice screen"],
        suggested_questions_for_doctor=questions_for_doctor,
        raw_patient_quote=clean_text,
    )

    elapsed_ms = round(max((time.perf_counter_ns() - start_ns) / 1_000_000, 0.4), 2)
    triage_id = f"HF-2026-{uuid.uuid4().hex[:4].upper()}"

    return TriageResponse(
        triage_id=triage_id,
        urgency_level=urgency_level,
        urgency_label=urgency_label,
        urgency_color=urgency_color,
        confidence_score=confidence,
        detected_language=language,
        engine_mode="BUILT_IN_CLINICAL_ENGINE",
        optional_ai_status="Offline deterministic clinical engine active",
        patient_summary=patient_summary,
        next_steps=next_steps,
        safe_home_care=safe_home_care,
        what_not_to_do=what_not_to_do,
        emergency_helplines={
            "ambulance": "108",
            "national_emergency": "112",
            "telemedicine": "eSanjeevani (esanjeevani.mohfw.gov.in)",
        },
        doctor_handoff_card=handoff_card,
        processing_time_ms=elapsed_ms,
        medical_disclaimer="Clinical triage guidance only — not a medical diagnosis. Always consult a licensed doctor.",
    )