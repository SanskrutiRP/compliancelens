import logging
import time
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from google import genai
from google.genai import types
from google.genai.errors import APIError
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

# 1. Configuration
class Settings(BaseSettings):
    gemini_api_key: str
    model_name: str = "gemini-2.5-flash"

    class Config:
        env_file = ".env"

settings = Settings()

# 2. Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("compliancelens")

# 3. Pydantic Schemas
class AskRequest(BaseModel):
    question: str = Field(..., min_length=5, description="Compliance or payments question")

class ComplianceResponse(BaseModel):
    answer: str = Field(..., description="Clear, accurate answer based on Indian payment regulations")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0 and 1")
    needs_more_info: bool = Field(..., description="True if the query is ambiguous or lacks context")

app = FastAPI(title="ComplianceLens API", version="0.1.0")
client = genai.Client(
    api_key=settings.gemini_api_key,
    http_options=types.HttpOptions(timeout=30000),  # 30 seconds in milliseconds
)

# 4. LLM Call with 1 Retry & Timeout
@retry(
    stop=stop_after_attempt(2),  # 1 initial attempt + 1 retry
    wait=wait_fixed(1),
    retry=retry_if_exception_type((APIError, TimeoutError, httpx.TimeoutException)),
    reraise=True
)
def query_llm(question: str) -> tuple[ComplianceResponse, dict]:
    response = client.models.generate_content(
        model=settings.model_name,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are a payments compliance assistant specializing in RBI Payment Aggregator (PA) "
                "guidelines and NPCI UPI/e-NACH mandate flows. Be concise and factual."
            ),
            response_mime_type="application/json",
            response_schema=ComplianceResponse,
        ),
    )
    parsed = ComplianceResponse.model_validate_json(response.text)
    usage = {
        "prompt_tokens": response.usage_metadata.prompt_token_count,
        "completion_tokens": response.usage_metadata.candidates_token_count,
        "total_tokens": response.usage_metadata.total_token_count,
    }
    return parsed, usage

# 5. Endpoint
@app.post("/ask", response_model=ComplianceResponse)
async def ask_question(payload: AskRequest):
    start_time = time.perf_counter()
    try:
        result, usage = query_llm(payload.question)
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        
        logger.info(
            f"status=success latency_ms={latency_ms} "
            f"prompt_tokens={usage['prompt_tokens']} "
            f"completion_tokens={usage['completion_tokens']}"
        )
        return result
    except Exception as e:
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.error(f"status=error latency_ms={latency_ms} error={str(e)}")
        raise HTTPException(status_code=502, detail="Failed to get response from LLM provider.")