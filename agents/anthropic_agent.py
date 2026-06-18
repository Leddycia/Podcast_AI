"""
Anthropic Claude agent.

Used by:
- CLAUDIO (main character)
- VOX (narrator)
"""

import os
from typing import List, Dict

from anthropic import Anthropic

from agents.base_agent import BaseAgent
from config import CharacterConfig


class AnthropicAgent(BaseAgent):
    """Character agent powered by the Anthropic Claude API."""
    
    # Default model - Sonnet 4.6 is the sweet spot for quality/cost as of 2026
    DEFAULT_MODEL = "claude-sonnet-4-6"
    
    def __init__(self, character: CharacterConfig, model: str = None):
        super().__init__(character)
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = model or self.DEFAULT_MODEL
    
    def _call_api(self, messages: List[Dict[str, str]]) -> str:
        """
        Call Anthropic's Messages API.
        Anthropic uses a separate `system` parameter (not a system message in the list).
        """
        response = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            system=self.character.system_prompt,
            messages=messages,
        )
        # Response content is a list of content blocks; we want the first text block
        return response.content[0].text
