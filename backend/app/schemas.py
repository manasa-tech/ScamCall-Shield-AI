from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class CallAnalyzeRequest(BaseModel):
    transcript: str = Field(..., min_length=5, description="Call transcript or suspicious message text")
    caller_number: Optional[str] = Field(default="Unknown", description="Incoming caller ID or phone number")
    model: str = Field(default="llama3.2", description="Local Ollama model name")


class CallAnalysisResponse(BaseModel):
    id: int
    caller_number: str
    risk_score: int = Field(..., ge=0, le=100)
    risk_level: str  # Low, Medium, High, Critical
    is_scam: bool
    scam_type: str
    indicators: List[str]
    summary: str
    recommended_action: str
    model_used: str
    created_at: datetime