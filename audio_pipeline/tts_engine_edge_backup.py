"""
TTS Engine: generates one MP3 per exchange using Edge TTS.

Each exchange in the transcript has a voice config (voice, rate, pitch)
that we pass directly to Edge TTS. Files are saved as 000_SPEAKER.mp3 etc.

Resilience:
  - 3 retry attempts per exchange with exponential backoff (2s, 4s, 8s)
  - Validates that the output file is non-empty after save
  - Distinguishes between transient failures (retry) and permanent ones (raise)
"""

import asyncio
from pathlib import Path
from typing import List, Dict, Optional

import edge_tts
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeRemainingColumn


console = Console()


# Retry configuration for Edge TTS calls (Microsoft has intermittent failures)
MAX_RETRIES = 3
RETRY_DELAY_BASE_SEC = 2  # exponential: 2s, 4s, 8s


class TTSEngine:
    """Generates audio files from transcript exchanges using Edge TTS."""
    
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def generate_all(
        self,
        exchanges: List[Dict],
        skip_existing: bool = False,
    ) -> List[Path]:
        """
        Generate one MP3 per exchange.
        
        Args:
            exchanges: list of exchange dicts from transcript.json
            skip_existing: if True, skip exchanges whose MP3 already exists
        
        Returns:
            List of paths to the generated MP3 files (in order).
        """
        paths = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "[cyan]Generating audio per exchange...", total=len(exchanges)
            )
            
            for ex in exchanges:
                idx = ex["index"]
                speaker = ex["speaker"]
                text = ex["text"]
                voice_cfg = ex.get("voice") or {}
                is_interrupt = ex.get("is_interrupt", False)
                
                # Filename: 000_VOX.mp3, 001_CLAUDIO.mp3, etc.
                marker = "_INT" if is_interrupt else ""
                filename = f"{idx:03d}_{speaker}{marker}.mp3"
                filepath = self.output_dir / filename
                
                if skip_existing and filepath.exists() and filepath.stat().st_size > 0:
                    progress.console.print(f"  ⏭️  Skipped existing: {filename}")
                    paths.append(filepath)
                    progress.advance(task)
                    continue
                
                voice = voice_cfg.get("voice", "en-US-AriaNeural")
                rate = voice_cfg.get("rate", "+0%")
                pitch = voice_cfg.get("pitch", "+0Hz")
                
                # Interruptions: slight rate boost for "cut-off energy"
                if is_interrupt:
                    rate = self._boost_rate(rate, additional_pct=10)
                
                try:
                    await self._generate_one_with_retry(
                        text, voice, rate, pitch, filepath,
                        on_retry=lambda attempt, err: progress.console.print(
                            f"  [yellow]⚠️  Attempt {attempt}/{MAX_RETRIES} "
                            f"for {filename}: {type(err).__name__}, retrying...[/]"
                        ),
                    )
                except Exception as e:
                    progress.console.print(
                        f"  [red]❌ Failed {filename} after {MAX_RETRIES} attempts: {e}[/]"
                    )
                    progress.console.print(
                        f"  [red]Text was: {text[:100]}...[/]"
                    )
                    progress.console.print(
                        f"  [red]Voice config: voice={voice}, rate={rate}, pitch={pitch}[/]"
                    )
                    raise
                
                paths.append(filepath)
                progress.advance(task)
        
        console.print(f"\n[green]✅ Generated {len(paths)} audio files in {self.output_dir}[/]\n")
        return paths
    
    async def _generate_one_with_retry(
        self, text: str, voice: str, rate: str, pitch: str,
        output_path: Path, on_retry=None,
    ):
        """Wrap _generate_one with retry logic for transient Edge TTS failures."""
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                await self._generate_one(text, voice, rate, pitch, output_path)
                # Verify the file is non-empty (Edge TTS sometimes saves empty files)
                if output_path.exists() and output_path.stat().st_size > 0:
                    return  # success
                raise edge_tts.exceptions.NoAudioReceived(
                    f"Edge TTS produced empty file for text: {text[:50]}..."
                )
            except (
                edge_tts.exceptions.NoAudioReceived,
                edge_tts.exceptions.WebSocketError if hasattr(edge_tts.exceptions, 'WebSocketError') else Exception,
                ConnectionError,
                TimeoutError,
            ) as e:
                last_error = e
                if attempt < MAX_RETRIES:
                    if on_retry:
                        on_retry(attempt, e)
                    wait = RETRY_DELAY_BASE_SEC ** attempt
                    await asyncio.sleep(wait)
                else:
                    raise
        if last_error:
            raise last_error
    
    async def _generate_one(
        self, text: str, voice: str, rate: str, pitch: str, output_path: Path,
    ):
        """Generate a single MP3 file via Edge TTS (one attempt, no retry)."""
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
        )
        await communicate.save(str(output_path))
    
    @staticmethod
    def _boost_rate(rate: str, additional_pct: int) -> str:
        """Add extra percentage to a rate string like '-15%' → '-5%' (with +10)."""
        try:
            sign = rate[0] if rate[0] in "+-" else "+"
            value = int(rate.lstrip("+-").rstrip("%"))
            if sign == "-":
                value -= additional_pct
            else:
                value += additional_pct
            return f"{value:+d}%"
        except Exception:
            return rate  # malformed, keep as-is
