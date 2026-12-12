from datetime import datetime, timezone
from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx

from app.schemas import CallAnalyzeRequest, CallAnalysisResponse
from app.services.scam_analyzer import OLLAMA_BASE_URL, analyze_transcript_with_ollama

app = FastAPI(
    title="ScamCall Shield AI Backend",
    version="1.0.0",
    description="Local LLM-powered scam call analysis API using FastAPI and Ollama.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory store for recent scans (can be replaced with SQLite/PostgreSQL in app/database/)
SCAN_HISTORY: List[CallAnalysisResponse] = []
_NEXT_ID = 1


@app.get("/health")
async def health_check():
    ollama_reachable = False
    available_models = []
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            if res.status_code == 200:
                ollama_reachable = True
                available_models = [m.get("name") for m in res.json().get("models", [])]
    except httpx.HTTPError:
        ollama_reachable = False

    return {
        "status": "ok",
        "ollama_reachable": ollama_reachable,
        "available_models": available_models,
    }


@app.post("/analyze", response_model=CallAnalysisResponse)
async def analyze_call(request: CallAnalyzeRequest):
    global _NEXT_ID

    try:
        result = await analyze_transcript_with_ollama(
            transcript=request.transcript,
            caller_number=request.caller_number or "Unknown",
            model=request.model,
        )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail=f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Run 'ollama serve' first.",
        )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama returned an error ({exc.response.status_code}). Check if model '{request.model}' is pulled.",
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(exc)}")

    record = CallAnalysisResponse(
        id=_NEXT_ID,
        caller_number=request.caller_number or "Unknown",
        risk_score=result["risk_score"],
        risk_level=result["risk_level"],
        is_scam=result["is_scam"],
        scam_type=result["scam_type"],
        indicators=result["indicators"],
        summary=result["summary"],
        recommended_action=result["recommended_action"],
        model_used=request.model,
        created_at=datetime.now(timezone.utc),
    )
    _NEXT_ID += 1
    SCAN_HISTORY.insert(0, record)
    return record


@app.get("/history", response_model=List[CallAnalysisResponse])
async def get_history():
    return SCAN_HISTORY