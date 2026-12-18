import os
import json
import re
import time
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError

load_dotenv()


class ModelAdapter:
    """Vendor-agnostic LLM/SLM adapter supporting Gemini (with 429 auto-retry) and Ollama."""

    def __init__(self, provider: str | None = None):
        load_dotenv(override=True)
        self.provider = (provider or os.getenv("ACTIVE_PROVIDER", "gemini")).lower()
        self.provider = (provider or os.getenv("ACTIVE_PROVIDER", "gemini")).lower()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")

        self.client = None
        if self.provider == "gemini" and self.gemini_api_key:
            self.client = genai.Client(api_key=self.gemini_api_key)

    def generate(self, prompt: str, system_role: str = "You are a helpful AI engineer.", temperature: float = 0.2) -> str:
        """Generate plain text or code from the active model provider."""
        if self.provider == "gemini":
            return self._call_gemini(prompt, system_role, temperature)
        elif self.provider == "ollama":
            return self._call_ollama(prompt, system_role, temperature)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

    def generate_json(self, prompt: str, system_role: str = "Return ONLY valid JSON.") -> dict:
        """Generate structured JSON output safely."""
        raw = self.generate(
            prompt=f"{prompt}\n\nIMPORTANT: Return ONLY raw valid JSON with no markdown fences or extra text.",
            system_role=system_role,
            temperature=0.1,
        )
        cleaned = self._extract_json(raw)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {}

    def _call_gemini(self, prompt: str, system_role: str, temperature: float) -> str:
        if not self.client:
            raise RuntimeError("GEMINI_API_KEY is missing in .env")

        max_attempts = 5
        for attempt in range(1, max_attempts + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_role,
                        temperature=temperature,
                    ),
                )
                return (response.text or "").strip()
            except APIError as e:
                 err_str = str(e)
                 if any(code in err_str for code in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                     wait_sec = 5 * attempt if "503" in err_str else 18 * attempt
                     print(f"   [Transient API Error] Retrying in {wait_sec}s (attempt {attempt}/{max_attempts})...")
                     time.sleep(wait_sec)
                 else:
                     raise
        raise RuntimeError("Gemini API failed after repeated 429 rate-limit retries.")

    def _call_ollama(self, prompt: str, system_role: str, temperature: float) -> str:
        payload = {
            "model": self.ollama_model,
            "prompt": f"System: {system_role}\n\nUser: {prompt}",
            "stream": False,
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=120.0) as client:
            res = client.post(f"{self.ollama_url}/api/generate", json=payload)
            res.raise_for_status()
            return res.json().get("response", "").strip()

    @staticmethod
    def _extract_json(text: str) -> str:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        return match.group(0) if match else text.strip()

    @staticmethod
    def extract_python_code(text: str) -> str:
        """Strip markdown ```python fences if the model includes them."""
        match = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
        return match.group(1).strip() if match else text.strip()
