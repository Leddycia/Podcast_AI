"""
Subtitle Writer: generates .srt file with timestamps synced to the full episode.

For long exchanges (>5 sec), splits into multiple subtitle entries at sentence
boundaries with proportional time distribution. This keeps TikTok-friendly
subtitle blocks (people read fast on mobile).

Each entry uses the format:
    SPEAKER: text wrapped on 2 lines max
"""

import re
from pathlib import Path
from typing import List, Dict, Tuple

from rich.console import Console


console = Console()


# === Subtitle constants ===
MAX_LINE_LENGTH = 42       # chars per subtitle line (TikTok mobile-friendly)
MAX_LINES_PER_SUB = 2      # never more than 2 lines per subtitle entry
SPLIT_THRESHOLD_MS = 5000  # exchanges longer than 5s get split into multiple subs


class SubtitleWriter:
    """Generates .srt subtitle file synced with the full episode audio."""
    
    def __init__(self, exchanges: List[Dict], timeline: List[Tuple[int, int]]):
        """
        Args:
            exchanges: list of exchange dicts
            timeline: list of (start_ms, end_ms) per exchange in the full episode
        """
        assert len(exchanges) == len(timeline)
        self.exchanges = exchanges
        self.timeline = timeline
    
    def write(self, output_path: Path) -> Path:
        """Write the .srt file."""
        entries = self._build_entries()
        
        lines = []
        for idx, entry in enumerate(entries, start=1):
            lines.append(str(idx))
            lines.append(f"{entry['start']} --> {entry['end']}")
            lines.append(entry["text"])
            lines.append("")  # blank line between entries
        
        output_path = Path(output_path)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        console.print(f"[green]  ✅ {output_path.name} ({len(entries)} subtitle entries)[/]")
        return output_path
    
    # ==========================================
    # Building entries
    # ==========================================
    
    def _build_entries(self) -> List[Dict]:
        """Build subtitle entries, splitting long exchanges."""
        entries = []
        
        for ex, (start_ms, end_ms) in zip(self.exchanges, self.timeline):
            speaker = ex["speaker"]
            text = ex["text"]
            duration_ms = end_ms - start_ms
            
            # Speaker prefix
            prefix = f"{speaker}: "
            full_text = prefix + text
            
            if duration_ms > SPLIT_THRESHOLD_MS:
                # Split long exchange into multiple subtitle entries
                chunks = self._split_long_text(text)
                chunk_durations = self._distribute_time(chunks, duration_ms)
                
                current = start_ms
                for i, (chunk, dur) in enumerate(zip(chunks, chunk_durations)):
                    chunk_text = (prefix if i == 0 else "") + chunk
                    wrapped = self._wrap_text(chunk_text)
                    entries.append({
                        "start": self._fmt_time(current),
                        "end": self._fmt_time(current + dur),
                        "text": wrapped,
                    })
                    current += dur
            else:
                wrapped = self._wrap_text(full_text)
                entries.append({
                    "start": self._fmt_time(start_ms),
                    "end": self._fmt_time(end_ms),
                    "text": wrapped,
                })
        
        return entries
    
    # ==========================================
    # Text utilities
    # ==========================================
    
    @staticmethod
    def _split_long_text(text: str) -> List[str]:
        """Split long text at sentence boundaries (period, question, exclamation)."""
        # Simple sentence splitter
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        # Filter empty
        sentences = [s.strip() for s in sentences if s.strip()]
        # If still only 1 chunk, split at commas as fallback
        if len(sentences) == 1 and len(text) > 80:
            sentences = re.split(r',\s+', text)
            sentences = [s.strip() for s in sentences if s.strip()]
        return sentences if sentences else [text]
    
    @staticmethod
    def _distribute_time(chunks: List[str], total_ms: int) -> List[int]:
        """Distribute total time proportionally to chunk character lengths."""
        char_counts = [max(1, len(c)) for c in chunks]
        total_chars = sum(char_counts)
        durations = [int(total_ms * c / total_chars) for c in char_counts]
        # Fix rounding so the sum equals total_ms
        diff = total_ms - sum(durations)
        if durations:
            durations[-1] += diff
        return durations
    
    @staticmethod
    def _wrap_text(text: str) -> str:
        """Wrap text to MAX_LINE_LENGTH chars per line, max MAX_LINES_PER_SUB lines."""
        words = text.split()
        lines = []
        current_line = ""
        
        for word in words:
            test_line = (current_line + " " + word).strip()
            if len(test_line) <= MAX_LINE_LENGTH:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
                if len(lines) >= MAX_LINES_PER_SUB:
                    # Stop wrapping, truncate the rest with "..."
                    current_line += "..."
                    break
        
        if current_line:
            lines.append(current_line)
        
        # Trim to max lines
        lines = lines[:MAX_LINES_PER_SUB]
        return "\n".join(lines)
    
    @staticmethod
    def _fmt_time(ms: int) -> str:
        """Format milliseconds as SRT timestamp HH:MM:SS,mmm."""
        total_s = ms // 1000
        h = total_s // 3600
        m = (total_s % 3600) // 60
        s = total_s % 60
        ms_part = ms % 1000
        return f"{h:02d}:{m:02d}:{s:02d},{ms_part:03d}"
