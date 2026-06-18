"""
Base class for all character agents.

Each agent wraps an AI API (Claude/GPT/Gemini/Grok) and maintains its own
conversation history so the character stays consistent across turns.
"""

from abc import ABC, abstractmethod
from typing import List, Dict

from config import CharacterConfig


class BaseAgent(ABC):
    """
    Abstract base class for character agents.
    
    Subclasses implement _call_api() with their specific API.
    The respond() method handles history tracking + response cleaning.
    """
    
    def __init__(self, character: CharacterConfig):
        self.character = character
        self.name = character.name
        self.history: List[Dict[str, str]] = []
    
    @abstractmethod
    def _call_api(self, messages: List[Dict[str, str]]) -> str:
        """
        Call the underlying API with the conversation history.
        Must be implemented by each subclass.
        
        Args:
            messages: List of {"role": "user"|"assistant", "content": str}
        
        Returns:
            The model's text response.
        """
        pass
    
    def respond(self, user_message: str) -> str:
        """
        Send a message to the agent, get a response, save to history.
        
        Args:
            user_message: What to tell the agent (typically "X said: ...")
        
        Returns:
            The agent's response, cleaned of name prefix/quotes.
        """
        # Add user turn to history
        self.history.append({"role": "user", "content": user_message})
        
        # Get model response
        raw_response = self._call_api(self.history)
        
        # Clean response (strip "NAME:" prefix and quotes if model added them)
        clean_response = self._clean_response(raw_response)
        
        # Save assistant turn (use CLEAN version so next turn doesn't see noise)
        self.history.append({"role": "assistant", "content": clean_response})
        
        return clean_response
    
    def _clean_response(self, response: str) -> str:
        """
        Strip common model artifacts:
        - "CLAUDIO: ..." prefix
        - Surrounding quotation marks
        - Leading/trailing whitespace
        """
        response = response.strip()
        
        # Strip "NAME:" prefix if present
        prefix_variants = [
            f"{self.name}:",
            f"{self.name} :",
            f"**{self.name}:**",
            f"**{self.name}**:",
        ]
        for prefix in prefix_variants:
            if response.startswith(prefix):
                response = response[len(prefix):].strip()
                break
        
        # Strip surrounding quotes (sometimes models wrap responses)
        if len(response) > 2:
            if (response[0] == '"' and response[-1] == '"') or \
               (response[0] == "'" and response[-1] == "'"):
                response = response[1:-1].strip()
        
        return response
