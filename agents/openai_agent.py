"""
OpenAI ChatGPT agent.

Used by:
- CHATTY

v2 changes:
  - Added temperature, frequency_penalty, presence_penalty to discourage
    CHATTY's tendency to fall into the same vocabulary pattern every response
  - Higher temperature = more variety in word choice
  - frequency_penalty > 0 = repeated tokens get downranked
  - presence_penalty > 0 = topics already mentioned get downranked
"""

import os
from typing import List, Dict

from openai import OpenAI

from agents.base_agent import BaseAgent
from config import CharacterConfig


class OpenAIAgent(BaseAgent):
    """Character agent powered by the OpenAI ChatGPT API."""
    
    # gpt-4o-mini = cheap and fast. Bump to "gpt-4o" if you want better
    # instruction-following at higher cost.
    DEFAULT_MODEL = "gpt-4o-mini"
    
    # Variety-boosting parameters
    # These are tuned for CHATTY specifically to break his repetition pattern.
    DEFAULT_TEMPERATURE = 1.15        # Higher than default 1.0 = more variety
    DEFAULT_FREQUENCY_PENALTY = 0.6   # 0 to 2: penalize already-used tokens
    DEFAULT_PRESENCE_PENALTY = 0.4    # 0 to 2: penalize already-used topics
    
    def __init__(
        self,
        character: CharacterConfig,
        model: str = None,
        temperature: float = None,
        frequency_penalty: float = None,
        presence_penalty: float = None,
    ):
        super().__init__(character)
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model or self.DEFAULT_MODEL
        self.temperature = temperature if temperature is not None else self.DEFAULT_TEMPERATURE
        self.frequency_penalty = (
            frequency_penalty if frequency_penalty is not None else self.DEFAULT_FREQUENCY_PENALTY
        )
        self.presence_penalty = (
            presence_penalty if presence_penalty is not None else self.DEFAULT_PRESENCE_PENALTY
        )
    
    def _call_api(self, messages: List[Dict[str, str]]) -> str:
        """Call OpenAI chat completions with variety params."""
        full_messages = [
            {"role": "system", "content": self.character.system_prompt}
        ] + messages
        
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=300,
            messages=full_messages,
            temperature=self.temperature,
            frequency_penalty=self.frequency_penalty,
            presence_penalty=self.presence_penalty,
        )
        return response.choices[0].message.content
