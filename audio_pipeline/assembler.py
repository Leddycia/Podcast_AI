"""
Audio Assembler: combines per-exchange MP3s into:
  - Round segments (intro / round_1 / round_2 / round_3 / outro)
  - Full episode (everything concatenated)

Uses pydub. Requires ffmpeg installed system-wide.

Pause logic (variable, context-aware):
  - Before an interruption       : 50ms   (cut-off effect)
  - After an interruption        : 400ms  (back to debate)
  - Around a VOX line            : 1000ms (dramatic silence)
  - Normal exchange transition   : 600ms  (natural pace)
  - First exchange (lead-in)     : 200ms  (small intro padding)
"""

from pathlib import Path
from typing import List, Dict, Tuple

from pydub import AudioSegment
from rich.console import Console


console = Console()


# === Pause constants (milliseconds) ===
LEAD_IN_PAUSE = 200
NORMAL_PAUSE = 600
PRE_INTERRUPT_PAUSE = 50     # almost zero (simulates cutting off)
POST_INTERRUPT_PAUSE = 400   # short re-entry
PRE_VOX_PAUSE = 1000         # dramatic silence before narrator
POST_VOX_PAUSE = 500         # quick continuation after narrator


class AudioAssembler:
    """Builds full episode and round segments from per-exchange MP3s."""
    
    def __init__(self, exchanges: List[Dict], audio_paths: List[Path], output_dir: Path):
        """
        Args:
            exchanges: list of exchange dicts (in order)
            audio_paths: list of MP3 paths matching exchanges (same order)
            output_dir: where to write segmented + full episode audio
        """
        assert len(exchanges) == len(audio_paths), \
            "exchanges and audio_paths must be same length"
        
        self.exchanges = exchanges
        self.audio_paths = audio_paths
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Pre-load all audio segments and durations
        console.print("[cyan]Loading audio segments...[/]")
        self.segments = [AudioSegment.from_mp3(str(p)) for p in audio_paths]
        self.durations_ms = [len(s) for s in self.segments]
        
        # Pre-compute pauses to apply BEFORE each exchange
        self.pauses_before = self._compute_pauses()
    
    # ==========================================
    # Pause computation
    # ==========================================
    
    def _compute_pauses(self) -> List[int]:
        """For each exchange, compute the pause to insert BEFORE it (in ms)."""
        pauses = []
        for i, ex in enumerate(self.exchanges):
            if i == 0:
                pauses.append(LEAD_IN_PAUSE)
                continue
            
            prev = self.exchanges[i - 1]
            cur = ex
            
            prev_speaker = prev["speaker"]
            cur_speaker = cur["speaker"]
            prev_is_interrupt = prev.get("is_interrupt", False)
            cur_is_interrupt = cur.get("is_interrupt", False)
            
            # Coming INTO an interruption: nearly zero (cut-off effect)
            if cur_is_interrupt:
                pauses.append(PRE_INTERRUPT_PAUSE)
                continue
            
            # Coming OUT of an interruption: short re-entry
            if prev_is_interrupt:
                pauses.append(POST_INTERRUPT_PAUSE)
                continue
            
            # Before VOX: dramatic silence
            if cur_speaker == "VOX":
                pauses.append(PRE_VOX_PAUSE)
                continue
            
            # After VOX: quick continuation
            if prev_speaker == "VOX":
                pauses.append(POST_VOX_PAUSE)
                continue
            
            # Normal exchange
            pauses.append(NORMAL_PAUSE)
        
        return pauses
    
    # ==========================================
    # Round segmentation
    # ==========================================
    
    def split_into_segments(self) -> List[Tuple[str, List[int]]]:
        """
        Identify VOX boundaries to split the episode into:
          - 00_intro    : the opening VOX
          - 01_round_1  : exchanges up to next VOX
          - 02_round_2  : ...
          - NN_outro    : the closing VOX
        
        Returns list of (segment_name, [exchange_indices])
        """
        # Find all VOX positions
        vox_positions = [
            i for i, e in enumerate(self.exchanges) if e["speaker"] == "VOX"
        ]
        
        if not vox_positions:
            return [("01_full", list(range(len(self.exchanges))))]
        
        segments = []
        
        # 1. Intro segment (first VOX alone, or first VOX + nothing else if it's the only one)
        intro_idx = vox_positions[0]
        segments.append(("00_intro", [intro_idx]))
        
        if len(vox_positions) == 1:
            # Just an intro VOX, rest is one big round
            rest = list(range(intro_idx + 1, len(self.exchanges)))
            if rest:
                segments.append(("01_round_1", rest))
            return segments
        
        # 2. Outro = last VOX
        outro_idx = vox_positions[-1]
        # 3. Middle VOX positions = round separators
        middle_voxs = vox_positions[1:-1]
        
        # Build round segments
        prev_boundary = intro_idx
        round_num = 1
        
        for vox_pos in middle_voxs:
            # Round content goes from previous boundary+1 to and INCLUDING this VOX transition
            content = list(range(prev_boundary + 1, vox_pos + 1))
            if content:
                segments.append((f"{len(segments):02d}_round_{round_num}", content))
                round_num += 1
            prev_boundary = vox_pos
        
        # Last round (between last middle VOX and outro)
        last_round = list(range(prev_boundary + 1, outro_idx))
        if last_round:
            segments.append((f"{len(segments):02d}_round_{round_num}", last_round))
        
        # Outro
        segments.append((f"{len(segments):02d}_outro", [outro_idx]))
        
        return segments
    
    # ==========================================
    # Audio building
    # ==========================================
    
    def _build_audio_for_indices(self, indices: List[int], lead_in_for_first: bool = True) -> AudioSegment:
        """Concatenate audio for given exchange indices, with pre-computed pauses."""
        result = AudioSegment.empty()
        for pos, i in enumerate(indices):
            # Apply pre-pause (skip lead-in if not the first segment globally)
            pause_ms = self.pauses_before[i]
            if pos == 0 and not lead_in_for_first:
                pause_ms = 0
            if pause_ms > 0:
                result += AudioSegment.silent(duration=pause_ms)
            result += self.segments[i]
        return result
    
    def build_segments(self) -> List[Path]:
        """Build per-round (+ intro/outro) MP3 segments and write to disk."""
        segments = self.split_into_segments()
        paths = []
        
        console.print(f"[cyan]Building {len(segments)} segments...[/]")
        for name, indices in segments:
            audio = self._build_audio_for_indices(indices, lead_in_for_first=False)
            out_path = self.output_dir / f"{name}.mp3"
            audio.export(str(out_path), format="mp3")
            duration_s = len(audio) / 1000
            console.print(f"  ✅ {name}.mp3 ({duration_s:.1f}s, {len(indices)} exchanges)")
            paths.append(out_path)
        
        return paths
    
    def build_full_episode(self, filename: str = "full_episode.mp3") -> Path:
        """Build the complete episode as one MP3."""
        console.print("[cyan]Building full episode...[/]")
        all_indices = list(range(len(self.exchanges)))
        audio = self._build_audio_for_indices(all_indices, lead_in_for_first=True)
        out_path = self.output_dir / filename
        audio.export(str(out_path), format="mp3")
        duration_s = len(audio) / 1000
        console.print(f"[green]  ✅ {filename} ({duration_s:.1f}s = {duration_s/60:.1f} min)[/]")
        return out_path
    
    # ==========================================
    # Timing exposure (for subtitle generation)
    # ==========================================
    
    def compute_timeline(self) -> List[Tuple[int, int]]:
        """
        Return list of (start_ms, end_ms) for each exchange in the FULL episode.
        Used by the subtitle generator to get exact timestamps.
        """
        timeline = []
        cursor = 0
        for i in range(len(self.exchanges)):
            cursor += self.pauses_before[i]
            start = cursor
            end = cursor + self.durations_ms[i]
            timeline.append((start, end))
            cursor = end
        return timeline
