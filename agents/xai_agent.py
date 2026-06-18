"""
xAI Grok agent.

Used by:
- GRON

v3.1 changes:
  - REMOVED presence_penalty and frequency_penalty
    → grok-4.3 is a reasoning model and rejects both parameters.
      Official xAI docs: "presencePenalty, frequencyPenalty, and stop
      cannot be used with reasoning models. Requests that include them
      return an error."
  - KEPT temperature (still supported and works to boost variety)
  - Anti-repetition is now handled by the prompt (gron.md v3 with banned phrases)
"""

import os
from typing import List, Dict

from openai import OpenAI

from agents.base_agent import BaseAgent
from config import CharacterConfig


class XAIAgent(BaseAgent):
    """Character agent powered by xAI Grok API (OpenAI-compatible)."""
    
    DEFAULT_MODEL = "grok-4.3"
    XAI_BASE_URL = "https://api.x.ai/v1"
    
    # Only temperature is supported by reasoning models.
    # Higher temperature still helps GRON vary vocabulary.
    DEFAULT_TEMPERATURE = 1.15
    
    def __init__(
        self,
        character: CharacterConfig,
        model: str = None,
        temperature: float = None,
    ):
        super().__init__(character)
        self.client = OpenAI(
            api_key=os.getenv("XAI_API_KEY"),
            base_url=self.XAI_BASE_URL,
        )
        self.model = model or self.DEFAULT_MODEL
        self.temperature = (
            temperature if temperature is not None else self.DEFAULT_TEMPERATURE
        )
    
    def _call_api(self, messages: List[Dict[str, str]]) -> str:
        """Call xAI chat completions. Reasoning models reject penalty params."""
        full_messages = [
            {"role": "system", "content": self.character.system_prompt}
        ] + messages
        
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=200,
            messages=full_messages,
            temperature=self.temperature,
        )
        return response.choices[0].message.content
