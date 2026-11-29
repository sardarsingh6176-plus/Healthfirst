from typing import Dict, List, Literal
from pydantic import BaseModel, Field

SupportedLanguage = Literal[
    "en-IN",
    "hi-IN",
    "te-IN",
    "ta-IN",
    "bn-IN",
    "mr-IN",
    "kn-IN",
]

UrgencyLevel = Literal[
    "IMMEDIATE_EMERGENCY",
    "DOCTOR_WITHIN_24H",
    "SELF_CARE_MONITOR",
]

UrgencyColor = Literal["red", "amber", "green"]

EngineMode = Literal[
    "BUILT_IN_CLINICAL_ENGINE",
    "OPTIONAL_LLM_ENHANCED",
]

RiskGroup = Literal[
    "General Adult",
    "Pediatric",
    "Elderly",
    "Maternal",
]


class TriageRequest(BaseModel):
    transcript: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Spoken or transcribed symptom description from the patient.",
    )
    language: SupportedLanguage = Field(
        default="en-IN",
        description="BCP-47 Indian language code selected by the patient.",
    )
    use_optional_ai: bool = Field(
        default=False,
        description="Optional toggle to enrich explanation if an external API key is set.",
    )


class DoctorHandoffCard(BaseModel):
    chief_complaint: str
    extracted_symptoms: List[str]
    duration: str
    severity: str
    patient_risk_group: RiskGroup
    red_flags_triggered: List[str]
    suggested_questions_for_doctor: List[str]
    raw_patient_quote: str


class TriageResponse(BaseModel):
    triage_id: str
    urgency_level: UrgencyLevel
    urgency_label: str
    urgency_color: UrgencyColor
    confidence_score: int = Field(..., ge=0, le=100)
    detected_language: str
    engine_mode: EngineMode
    optional_ai_status: str
    patient_summary: str
    next_steps: List[str]
    safe_home_care: List[str]
    what_not_to_do: List[str]
    emergency_helplines: Dict[str, str]
    doctor_handoff_card: DoctorHandoffCard
    processing_time_ms: float
    medical_disclaimer: str


class SampleScenario(BaseModel):
    id: str
    title: str
    tag: str
    urgency_preview: UrgencyColor
    language: SupportedLanguage
    language_label: str
    transcript: str