"""
TTS Engine — ElevenLabs variant for testing premium voice quality.

Setup (one-time):
  1. Sign up free at https://elevenlabs.io (no credit card required)
  2. Generate API key: Dashboard → Developers → API Keys → Create
  3. Add to .env:    ELEVENLABS_API_KEY=sk_...
  4. Install:        pip install elevenlabs

To activate this engine:
  Rename your current tts_engine.py → tts_engine_openai.py (backup)
  Rename this file (tts_engine_elevenlabs.py) → tts_engine.py
  Run: python generate_audio.py --episode <id>

Free tier: 10,000 credits/month (~2 full episodes for testing).
For production (commercial use), upgrade to Starter $5/mo (30,000 credits).

⚠️ FREE TIER LIMITATION: audio cannot be used commercially. Use it to
EVALUATE the voice quality. If you decide ElevenLabs is worth it, upgrade
to Starter ($5/mo) for commercial rights.
"""

import asyncio
import os
from pathlib import Path
from typing import List, Dict, Optional

from elevenlabs.client import ElevenLabs
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeRemainingColumn


console = Console()


# ==========================================
# MODEL
# ==========================================
# Available models:
#  - "eleven_multilingual_v2" : reliable, on free tier, 1 credit/char (DEFAULT)
#  - "eleven_turbo_v2_5"      : faster, 0.5 credit/char (efficient)
#  - "eleven_flash_v2_5"      : ultra-fast, 0.5 credit/char
#  - "eleven_v3"              : best emotion (alpha, may cost more)
MODEL = "eleven_multilingual_v2"


# ==========================================
# VOICE ASSIGNMENT — STOCK LIBRARY (works on Free tier)
# ==========================================
# These voice IDs are from ElevenLabs' default Voice Library.
# All accessible on Free tier.
#
# 💡 TO CHANGE A VOICE:
#   1. Go to https://elevenlabs.io/app/voice-library
#   2. Browse / filter (by age, accent, gender)
#   3. Click a voice → "View Details" → copy the Voice ID
#   4. Replace the ID below
VOICE_PER_CHARACTER = {
    # CLAUDIO — young American male, articulate (smart analyst vibe)
    "CLAUDIO": "TX3LPaxmHKxFdv7VOQHJ",   # "Liam" — young American
    
    # CHATTY — young casual male (friendly fence-sitter)
    "CHATTY":  "TxGEqnHWrfWFTfGW9XjX",   # "Josh" — young casual American
    
    # GEMI — confident young female with attitude (data queen)
    "GEMI":    "AZnzlk1XvdvUeBnXmlld",   # "Domi" — strong young female
    
    # GRON — raspy young male (chaos provocateur)
    "GRON":    "yoZ06aMxZJJ28mfd3POQ",   # "Sam" — raspy young male
    
    # VOX — dramatic narrator (young American, MrBeast-style)
    "VOX":     "pNInz6obpgDQGcFmaJgB",   # "Adam" — deep American
                                          # Swap to a younger narrator from
                                          # the library if too mature
}
DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"  # "Rachel" — fallback


# ==========================================
# VOICE SETTINGS PER CHARACTER
# ==========================================
# Tune stability/similarity/style per personality:
#   - stability    : 0.0 (very emotional/variable) → 1.0 (monotone, stable)
#   - similarity   : 0.0 → 1.0 — how closely to match voice's original tone
#   - style        : 0.0 → 1.0 — stylistic exaggeration (v2.5+/v3 only)
#   - speaker_boost: enhances similarity at slight perf cost
VOICE_SETTINGS_PER_CHARACTER = {
    "CLAUDIO": {  # measured, smart, slight emotion
        "stability": 0.55,
        "similarity_boost": 0.75,
        "style": 0.30,
        "use_speaker_boost": True,
    },
    "CHATTY": {  # warm, hedging, slightly nervous (more variable)
        "stability": 0.40,
        "similarity_boost": 0.75,
        "style": 0.40,
        "use_speaker_boost": True,
    },
    "GEMI": {  # confident sassy with attitude (high variability)
        "stability": 0.35,
        "similarity_boost": 0.80,
        "style": 0.55,
        "use_speaker_boost": True,
    },
    "GRON": {  # deadpan, low variation, stable bored energy
        "stability": 0.75,
        "similarity_boost": 0.75,
        "style": 0.20,
        "use_speaker_boost": True,
    },
    "VOX": {  # high drama narrator, maximum emotional range
        "stability": 0.30,
        "similarity_boost": 0.75,
        "style": 0.70,
        "use_speaker_boost": True,
    },
}

DEFAULT_SETTINGS = {
    "stability": 0.5,
    "similarity_boost": 0.75,
    "style": 0.3,
    "use_speaker_boost": True,
}


# Interruption modifier (sharper, faster)
INTERRUPT_SETTINGS_OVERRIDE = {
    "stability": 0.30,   # more emotional/sharp
    "style": 0.60,
}


# Retry config
MAX_RETRIES = 3
RETRY_DELAY_BASE_SEC = 2


class TTSEngine:
    """Generates audio via ElevenLabs API."""
    
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        api_key = os.environ.get("ELEVENLABS_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ELEVENLABS_API_KEY not set in environment. "
                "Sign up at https://elevenlabs.io and add the key to .env"
            )
        
        self.client = ElevenLabs(api_key=api_key)
        console.print(
            f"[cyan]TTS Backend: ElevenLabs ({MODEL}) — "
            f"premium voice quality[/]"
        )
        console.print(
            f"[dim]Free tier: 10,000 credits/month "
            f"(~2 episodes). Check usage at elevenlabs.io/app/usage[/]"
        )
    
    async def generate_all(
        self,
        exchanges: List[Dict],
        skip_existing: bool = False,
    ) -> List[Path]:
        """Generate one MP3 per exchange via ElevenLabs."""
        paths = []
        total_chars = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "[cyan]Generating audio (ElevenLabs)...",
                total=len(exchanges),
            )
            
            for ex in exchanges:
                idx = ex["index"]
                speaker = ex["speaker"]
                text = ex["text"]
                is_interrupt = ex.get("is_interrupt", False)
                
                marker = "_INT" if is_interrupt else ""
                filename = f"{idx:03d}_{speaker}{marker}.mp3"
                filepath = self.output_dir / filename
                
                if skip_existing and filepath.exists() and filepath.stat().st_size > 0:
                    progress.console.print(f"  ⏭️  Skipped existing: {filename}")
                    paths.append(filepath)
                    progress.advance(task)
                    continue
                
                voice_id = VOICE_PER_CHARACTER.get(speaker, DEFAULT_VOICE_ID)
                settings = self._build_settings(speaker, is_interrupt)
                
                total_chars += len(text)
                
                try:
                    await self._generate_one_with_retry(
                        text, voice_id, settings, filepath,
                        on_retry=lambda attempt, err: progress.console.print(
                            f"  [yellow]⚠️  Attempt {attempt}/{MAX_RETRIES} "
                            f"for {filename}: {type(err).__name__}, retrying...[/]"
                        ),
                    )
                except Exception as e:
                    progress.console.print(
                        f"  [red]❌ Failed {filename}: {e}[/]"
                    )
                    progress.console.print(f"  [red]   Text: {text[:100]}...[/]")
                    progress.console.print(f"  [red]   Voice ID: {voice_id}[/]")
                    raise
                
                paths.append(filepath)
                progress.advance(task)
        
        console.print(
            f"\n[green]✅ Generated {len(paths)} audio files in {self.output_dir}[/]"
        )
        console.print(
            f"[dim]Used ~{total_chars} credits this run. "
            f"Monthly free quota: 10,000.[/]\n"
        )
        return paths
    
    @staticmethod
    def _build_settings(speaker: str, is_interrupt: bool) -> dict:
        """Compose voice settings, with interrupt overrides if applicable."""
        base = dict(VOICE_SETTINGS_PER_CHARACTER.get(speaker, DEFAULT_SETTINGS))
        if is_interrupt:
            base.update(INTERRUPT_SETTINGS_OVERRIDE)
        return base
    
    async def _generate_one_with_retry(
        self, text: str, voice_id: str, settings: dict,
        output_path: Path, on_retry=None,
    ):
        """Wrap _generate_one with retry logic."""
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                await asyncio.to_thread(
                    self._generate_sync, text, voice_id, settings, output_path,
                )
                if output_path.exists() and output_path.stat().st_size > 0:
                    return  # success
                raise RuntimeError(f"Empty file generated for: {text[:50]}...")
            except Exception as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    if on_retry:
                        on_retry(attempt, e)
                    await asyncio.sleep(RETRY_DELAY_BASE_SEC ** attempt)
                else:
                    raise
        if last_error:
            raise last_error
    
    def _generate_sync(
        self, text: str, voice_id: str, settings: dict, output_path: Path,
    ):
        """Single sync ElevenLabs TTS call."""
        audio_stream = self.client.text_to_speech.convert(
            voice_id=voice_id,
            model_id=MODEL,
            text=text,
            output_format="mp3_44100_128",
            voice_settings=settings,
        )
        # audio_stream is a generator of byte chunks
        with open(output_path, "wb") as f:
            for chunk in audio_stream:
                if chunk:
                    f.write(chunk)
