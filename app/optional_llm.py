import json
import os
import re
from typing import Tuple

import httpx

from app.models import EngineMode, TriageResponse


def _extract_json_object(raw_text: str) -> dict:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}
    return {}


def maybe_enhance_with_llm(
    response: TriageResponse,
    use_optional_ai: bool,
) -> TriageResponse:
    """
    Zero-Key Safe Enhancer:
    - If toggle is OFF -> returns deterministic response immediately.
    - If toggle is ON and no key is configured -> returns HTTP 200 deterministic response
      with 'Key not set — running in built-in offline clinical mode'.
    - If a key IS set -> attempts a 6s bounded call to refine phrasing ONLY
      (never overrides deterministic red-flag urgency), gracefully falling back on any error.
    """
    if not use_optional_ai:
        response.engine_mode = "BUILT_IN_CLINICAL_ENGINE"
        response.optional_ai_status = "Offline deterministic clinical engine active"
        return response

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not gemini_key and not openai_key:
        response.engine_mode = "BUILT_IN_CLINICAL_ENGINE"
        response.optional_ai_status = "Key not set — running in built-in offline clinical mode"
        return response

    prompt = (
        "You are a cautious Indian primary-care triage communication assistant. "
        "Rewrite the patient_summary in 2 simple, empathetic sentences and provide 3 concise questions for the doctor. "
        "Do NOT diagnose and do NOT contradict the assigned urgency tier.\n"
        f"Urgency Tier: {response.urgency_level}\n"
        f"Patient Quote: {response.doctor_handoff_card.raw_patient_quote}\n"
        f"Extracted Symptoms: {', '.join(response.doctor_handoff_card.extracted_symptoms)}\n"
        "Return ONLY valid JSON: "
        '{"patient_summary": "...", "suggested_questions_for_doctor": ["...", "...", "..."]}'
    )

    enriched_text = ""
    provider_used = ""

    try:
        with httpx.Client(timeout=6.0) as client:
            if gemini_key:
                provider_used = "Gemini"
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"gemini-2.0-flash:generateContent?key={gemini_key}"
                )
                r = client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.2},
                    },
                )
                r.raise_for_status()
                data = r.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        enriched_text = parts[0].get("text", "")
            elif openai_key:
                provider_used = "OpenAI"
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "temperature": 0.2,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                r.raise_for_status()
                data = r.json()
                choices = data.get("choices", [])
                if choices:
                    enriched_text = choices[0].get("message", {}).get("content", "")

        parsed = _extract_json_object(enriched_text)
        new_summary = str(parsed.get("patient_summary", "")).strip()
        new_questions = parsed.get("suggested_questions_for_doctor")

        if len(new_summary) >= 20:
            response.patient_summary = new_summary
            if isinstance(new_questions, list) and len(new_questions) >= 2:
                response.doctor_handoff_card.suggested_questions_for_doctor = [
                    str(q).strip() for q in new_questions[:4] if str(q).strip()
                ]
            response.engine_mode = "OPTIONAL_LLM_ENHANCED"
            response.optional_ai_status = f"Enhanced phrasing via {provider_used} (deterministic red-flag guard active)"
            return response

    except Exception:
        pass

    # Guaranteed safe fallback — never raises HTTP 500
    response.engine_mode = "BUILT_IN_CLINICAL_ENGINE"
    response.optional_ai_status = "External AI unreachable — safely fell back to built-in offline clinical mode"
    return response


def get_key_status() -> Tuple[bool, EngineMode]:
    has_key = bool(os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip())
    mode: EngineMode = "OPTIONAL_LLM_ENHANCED" if has_key else "BUILT_IN_CLINICAL_ENGINE"
    return has_key, mode