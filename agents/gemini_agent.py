"""
Google Gemini agent.

Used by:
- GEMI

v3 changes:
  - MIN_INTERVAL_SEC = 1 (billing is now enabled, free-tier RPM limits no longer apply)
  - Retry logic kept as a safety net for transient errors
  - Still parses suggested retry delay from API errors
"""

import os
import re
import time
from typing import List, Dict

import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted, ServiceUnavailable, DeadlineExceeded

from agents.base_agent import BaseAgent
from config import CharacterConfig


class GeminiAgent(BaseAgent):
    """Character agent powered by Google Gemini API (with billing enabled)."""
    
    # Default model. With billing enabled, you can also use:
    #   - "gemini-2.5-pro" (highest quality, slightly higher cost)
    #   - "gemini-2.5-flash" (fast and cheap, recommended default)
    #   - "gemini-3.5-flash" (newest flash, if you have access)
    DEFAULT_MODEL = "gemini-2.5-flash"
    
    # Retry config (kept as safety net)
    MAX_RETRIES = 5
    BASE_BACKOFF_SEC = 5
    
    # Minimum interval between calls. With billing enabled, paid tier limits
    # are ~1000+ RPM so a 1-second floor is enough to avoid any spike issues.
    MIN_INTERVAL_SEC = 1
    
    _last_call_time = 0   # class-level: shared across all instances
    
    def __init__(self, character: CharacterConfig, model: str = None):
        super().__init__(character)
        genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
        
        self.model_name = model or self.DEFAULT_MODEL
        self.model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=character.system_prompt,
        )
    
    def _call_api(self, messages: List[Dict[str, str]]) -> str:
        """Call Gemini with retry on rate limit / transient errors."""
        # Light interval to avoid micro-bursts
        elapsed = time.time() - GeminiAgent._last_call_time
        if elapsed < self.MIN_INTERVAL_SEC:
            time.sleep(self.MIN_INTERVAL_SEC - elapsed)
        
        # Convert messages to Gemini format
        gemini_messages = [
            {
                "role": "user" if msg["role"] == "user" else "model",
                "parts": [msg["content"]],
            }
            for msg in messages
        ]
        
        # Retry loop with exponential backoff
        last_error = None
        for attempt in range(self.MAX_RETRIES):
            try:
                response = self.model.generate_content(gemini_messages)
                GeminiAgent._last_call_time = time.time()
                return response.text
            
            except (ResourceExhausted, ServiceUnavailable, DeadlineExceeded) as e:
                last_error = e
                if attempt == self.MAX_RETRIES - 1:
                    break
                
                err_str = str(e)
                wait_seconds = self._parse_retry_delay(err_str)
                if wait_seconds is None:
                    wait_seconds = self.BASE_BACKOFF_SEC * (2 ** attempt)
                wait_seconds += 2
                
                print(f"  ⏳ Gemini transient error. Retry {attempt+1}/{self.MAX_RETRIES} "
                      f"in {wait_seconds:.0f}s...")
                time.sleep(wait_seconds)
        
        raise RuntimeError(
            f"Gemini API failed after {self.MAX_RETRIES} retries. "
            f"Last error: {last_error}"
        )
    
    @staticmethod
    def _parse_retry_delay(error_str: str) -> float:
        """Extract the suggested retry delay from the API error if present."""
        match = re.search(r'retry in (\d+(?:\.\d+)?)s', error_str)
        if match:
            return float(match.group(1))
        match = re.search(r'retry_delay\s*\{\s*seconds:\s*(\d+)', error_str)
        if match:
            return float(match.group(1))
        return None
