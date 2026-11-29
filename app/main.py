from pathlib import Path
from typing import List

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.clinical_engine import run_deterministic_triage
from app.lexicon import SAMPLE_SCENARIOS, SUPPORTED_LANGUAGES
from app.models import SampleScenario, TriageRequest, TriageResponse
from app.optional_llm import get_key_status, maybe_enhance_with_llm

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Healthfirst — Voice-First Clinical Triage for Bharat",
    description="Multilingual voice-first healthcare triage & Doctor Handoff Summary Card generator.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health_check() -> dict:
    has_key, _ = get_key_status()
    return {
        "status": "ok",
        "app_name": "Healthfirst",
        "engine_mode": "BUILT_IN_CLINICAL_ENGINE",
        "supported_languages_count": len(SUPPORTED_LANGUAGES),
        "supported_languages": SUPPORTED_LANGUAGES,
        "optional_ai_key_configured": has_key,
        "zero_key_ready": True,
    }


@app.get("/api/samples", response_model=List[SampleScenario])
def get_sample_scenarios() -> List[SampleScenario]:
    return [SampleScenario(**item) for item in SAMPLE_SCENARIOS]


@app.post("/api/triage", response_model=TriageResponse)
def perform_triage(payload: TriageRequest) -> TriageResponse:
    base_result = run_deterministic_triage(
        transcript=payload.transcript,
        language=payload.language,
    )
    final_result = maybe_enhance_with_llm(
        response=base_result,
        use_optional_ai=payload.use_optional_ai,
    )
    return final_result