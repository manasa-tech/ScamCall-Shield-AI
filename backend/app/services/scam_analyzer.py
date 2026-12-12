import json
import os
from typing import Any, Dict
import httpx

OLLAMA_BASE_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

SYSTEM_PROMPT = """You are ScamCall Shield AI, an expert cybersecurity and fraud-detection analyst.
Analyze the provided phone call transcript or message for scam indicators such as:
- Impersonation (bank, police, tax/cyber cell, tech support, delivery)
- Urgency, threats, arrest/account-suspension fear, or secrecy
- Requests for OTP, PIN, passwords, remote-access apps, UPI/bank transfers, or gift cards

Respond ONLY with valid JSON using this exact schema:
{
  "risk_score": <integer from 0 to 100>,
  "risk_level": "<Low | Medium | High | Critical>",
  "is_scam": <true or false>,
  "scam_type": "<e.g., Digital Arrest / Bank KYC / Tech Support / Legitimate Call>",
  "indicators": ["<short red flag 1>", "<short red flag 2>"],
  "summary": "<concise 1-2 sentence explanation>",
  "recommended_action": "<clear advice for the user>"
}"""


async def analyze_transcript_with_ollama(transcript: str, caller_number: str, model: str) -> Dict[str, Any]:
    user_prompt = f"Caller: {caller_number}\nTranscript:\n{transcript}"

    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "options": {
            "temperature": 0.2
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
        response.raise_for_status()
        data = response.json()

    raw_content = data.get("message", {}).get("content", "{}")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError:
        parsed = {
            "risk_score": 50,
            "risk_level": "Medium",
            "is_scam": False,
            "scam_type": "Unparsed Response",
            "indicators": ["Model returned non-JSON output"],
            "summary": raw_content[:300],
            "recommended_action": "Verify the caller through an official channel before sharing any information.",
        }

    risk_score = max(0, min(100, int(parsed.get("risk_score", 0))))
    indicators = parsed.get("indicators") or []
    if not isinstance(indicators, list):
        indicators = [str(indicators)]

    return {
        "risk_score": risk_score,
        "risk_level": str(parsed.get("risk_level", "Low")),
        "is_scam": bool(parsed.get("is_scam", risk_score >= 60)),
        "scam_type": str(parsed.get("scam_type", "Unknown")),
        "indicators": [str(item) for item in indicators],
        "summary": str(parsed.get("summary", "No summary provided.")),
        "recommended_action": str(parsed.get("recommended_action", "Hang up and verify independently.")),
    }