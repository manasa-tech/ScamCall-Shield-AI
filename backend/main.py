from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="ScamCall Shield AI API",
    description="Backend API for real-time scam call detection and analytics",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CallAnalysisRequest(BaseModel):
    caller_number: Optional[str] = "Unknown"
    transcript: str


class CallAnalysisResponse(BaseModel):
    caller_number: str
    is_scam: bool
    risk_score: float
    risk_level: str
    detected_indicators: List[str]
    recommendation: str
    timestamp: str


call_logs: List[CallAnalysisResponse] = []

SCAM_KEYWORDS = {
    "otp": 30,
    "one time password": 30,
    "bank account": 20,
    "kyc": 25,
    "blocked": 15,
    "suspended": 15,
    "urgent": 15,
    "lottery": 35,
    "winner": 25,
    "customs": 25,
    "parcel": 20,
    "digital arrest": 45,
    "police": 20,
    "upi": 20,
    "pin": 25,
    "cvv": 35,
    "anydesk": 40,
    "teamviewer": 40,
}


def evaluate_transcript(caller_number: str, transcript: str) -> CallAnalysisResponse:
    text = transcript.lower()
    score = 0.0
    indicators = []

    for keyword, weight in SCAM_KEYWORDS.items():
        if keyword in text:
            score += weight
            indicators.append(f"Keyword match: '{keyword}'")

    risk_score = min(score, 100.0)
    is_scam = risk_score >= 50.0

    if risk_score >= 75:
        risk_level = "Critical"
        recommendation = "Disconnect immediately. Do not share OTP, PIN, or install screen-sharing apps."
    elif risk_score >= 50:
        risk_level = "High"
        recommendation = "Likely scam attempt. Verify independently via official bank/agency channels."
    elif risk_score >= 25:
        risk_level = "Medium"
        recommendation = "Proceed with caution. Avoid sharing sensitive personal details."
    else:
        risk_level = "Low"
        recommendation = "No immediate scam patterns detected."

    result = CallAnalysisResponse(
        caller_number=caller_number or "Unknown",
        is_scam=is_scam,
        risk_score=risk_score,
        risk_level=risk_level,
        detected_indicators=indicators if indicators else ["None"],
        recommendation=recommendation,
        timestamp=datetime.now().isoformat(),
    )
    call_logs.append(result)
    return result


@app.get("/")
async def root():
    return {"status": "online", "service": "ScamCall Shield AI Backend"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/analyze", response_model=CallAnalysisResponse)
async def analyze_call(payload: CallAnalysisRequest):
    if not payload.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty.")
    return evaluate_transcript(payload.caller_number, payload.transcript)


@app.post("/analyze-audio", response_model=CallAnalysisResponse)
async def analyze_audio(
    file: UploadFile = File(...),
    caller_number: str = "Unknown",
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No audio file uploaded.")
    sample_transcript = "Your bank KYC is suspended. Share your OTP immediately to avoid block."
    return evaluate_transcript(caller_number, sample_transcript)


@app.get("/history", response_model=List[CallAnalysisResponse])
async def get_call_history():
    return call_logs
