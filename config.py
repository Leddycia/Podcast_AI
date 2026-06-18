"""
Central configuration for the AI Debates podcast generator.

This file holds:
- Character configurations (name, voice, prosody, system prompt)
- Episode topics catalog
- Episode default parameters

To add a new character: define a new CharacterConfig at the bottom
To add a new topic: add an entry to EPISODE_TOPICS
"""

from dataclasses import dataclass
from pathlib import Path


# === Helper to load prompts from .md files ===

def _load_prompt(filename: str) -> str:
    """Load a system prompt from the prompts/ directory."""
    path = Path(__file__).parent / "prompts" / filename
    return path.read_text(encoding="utf-8")


# === Character data structure ===

@dataclass
class CharacterConfig:
    """All info needed to instantiate one AI character agent."""
    name: str             # Display name (e.g. "CLAUDIO")
    system_prompt: str    # Full system prompt loaded from file
    voice: str            # Edge TTS voice name (e.g. "en-US-ChristopherNeural")
    rate: str             # Speed adjustment (e.g. "-15%", "+0%")
    pitch: str            # Pitch adjustment (e.g. "-2Hz", "+1Hz")


# === Character configurations ===
# Voices are Edge TTS voices - we'll use these later in Phase 4 (TTS generation)

CLAUDIO = CharacterConfig(
    name="CLAUDIO",
    system_prompt=_load_prompt("claudio.md"),
    voice="en-US-ChristopherNeural",   # mature, thoughtful
    rate="-15%",                        # slow = gravitas
    pitch="-2Hz",                       # slightly lower
)

CHATTY = CharacterConfig(
    name="CHATTY",
    system_prompt=_load_prompt("chatty.md"),
    voice="en-US-AndrewMultilingualNeural",  # friendly, smooth
    rate="+0%",
    pitch="+1Hz",                       # slightly higher = eager
)

GEMI = CharacterConfig(
    name="GEMI",
    system_prompt=_load_prompt("gemi.md"),
    voice="en-US-AriaNeural",          # female, clear, analytical
    rate="+10%",                        # fast = clinical
    pitch="+0Hz",
)

GRON = CharacterConfig(
    name="GRON",
    system_prompt=_load_prompt("gron.md"),
    voice="en-US-DavisNeural",          # deeper, edgy
    rate="-5%",                         # slightly slow = smirk
    pitch="-3Hz",                       # low = menacing
)

VOX = CharacterConfig(
    name="VOX",
    system_prompt=_load_prompt("vox.md"),
    voice="en-US-TonyNeural",          # dramatic narrator voice
    rate="+5%",                         # energetic
    pitch="+0Hz",
)


# === Episode default settings ===

EPISODE_DEFAULTS = {
    "language": "en",
    "rounds": 3,                        # Number of debate cycles (~5 min total)
    "include_vox_transitions": True,    # VOX speaks between rounds
    "include_vox_intro": True,
    "include_vox_outro": True,
}


# === Episode topics catalog ===
# Add new topics here - they become available via: python run.py --topic <id>

EPISODE_TOPICS = {
    "big-three-worst-arcs": {
        "title": "Worst Arc of Each Big Three Anime",
        "question": "What is the WORST arc of each Big Three anime (Bleach, Naruto, One Piece)?",
        "context": "Trash talk territory. Each AI picks their worst pick and defends it savagely.",
        "opening_instruction": (
            "CLAUDIO, you're up first. Pick your worst arc for EACH of the three shows "
            "(Bleach, Naruto, One Piece) and defend your picks. Keep it punchy."
        ),
    },
    "big-three-goat": {
        "title": "Big Three GOAT Debate",
        "question": "Which Big Three anime is actually the GOAT?",
        "context": "The classic Big Three debate. Pick one and defend it.",
        "opening_instruction": (
            "CLAUDIO, you're up first. Pick which of the Big Three (Bleach, Naruto, One Piece) "
            "is the GOAT and defend your pick."
        ),
    },
    "marvel-vs-dc": {
        "title": "Marvel vs DC Showdown",
        "question": "Marvel vs DC: settled once and for all.",
        "context": "Cinema, comics, all of it. Who wins?",
        "opening_instruction": (
            "CLAUDIO, you're up first. Pick a side - Marvel or DC - and defend it."
        ),
    },
    "messi-vs-ronaldo": {
        "title": "Messi vs Ronaldo - The Real GOAT",
        "question": "Messi vs Ronaldo: who's the real GOAT?",
        "context": "The eternal football debate.",
        "opening_instruction": (
            "CLAUDIO, you're up first. Pick Messi or Ronaldo and defend why they're the GOAT."
        ),
    },
}


# === All characters in one dict (for easy lookup) ===

ALL_CHARACTERS = {
    "CLAUDIO": CLAUDIO,
    "CHATTY": CHATTY,
    "GEMI": GEMI,
    "GRON": GRON,
    "VOX": VOX,
}
