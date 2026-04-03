import os
import time
import logging
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise ValueError("Missing GROQ_API_KEY in environment")

client = Groq(api_key=API_KEY)

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# ✅ FIX: ensure logs directory exists BEFORE logging setup
os.makedirs("logs", exist_ok=True)

# Setup logging
logging.basicConfig(
    filename="logs/llm.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def safe_extract_response(response):
    try:
        return response.choices[0].message.content.strip()
    except Exception:
        return None


def call_llm(
    prompt: str,
    system_prompt=None,
    temperature: float = 0.3,
    retries: int = 2,
    max_tokens: int = 1500,
) -> str:
    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    messages.append({"role": "user", "content": prompt})

    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            content = safe_extract_response(response)

            if not content:
                raise ValueError("Empty response from LLM")

            logging.info("LLM call successful")
            return content

        except Exception as e:
            error_str = str(e).lower()

            if "rate_limit" in error_str or "429" in error_str:
                # Short wait — agents have fallbacks so no need to wait long
                wait = min(15, 10 * (attempt + 1))
                print(f"[LLM] Rate limit hit (attempt {attempt+1}/{retries}). Waiting {wait}s...")
                logging.warning(f"Rate limit. Waiting {wait}s. Error: {e}")
            else:
                wait = min(10, 5 * (attempt + 1))
                print(f"[LLM] Error: {e}. Retrying in {wait}s...")
                logging.warning(f"LLM error: {e}")

            time.sleep(wait)

    logging.error("LLM call failed after retries")
    raise RuntimeError("LLM call failed after retries.")