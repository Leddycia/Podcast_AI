"""
Transcript manager: saves the generated dialogue to disk.

v2 changes:
  - Supports `is_interrupt` flag on each exchange
  - Markdown output marks interruptions with ⚡

Output formats:
  - transcript.json   : structured data for the TTS step
  - transcript.md     : human-readable for review/editing
  - raw_log.txt       : append-only log written during generation (debug)
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict

from config import ALL_CHARACTERS


class TranscriptManager:
    """Builds and persists an episode transcript."""
    
    def __init__(self, episode_id: str, topic: str, language: str = "en"):
        self.episode_id = episode_id
        self.topic = topic
        self.language = language
        self.created_at = datetime.now().isoformat()
        self.exchanges: List[Dict] = []
        
        # Output directory
        self.output_dir = Path("episodes") / episode_id
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Append-only log (in case script crashes mid-generation)
        self.log_path = self.output_dir / "raw_log.txt"
        self.log_file = open(self.log_path, "w", encoding="utf-8")
        self.log_file.write(f"=== Episode: {episode_id} ===\n")
        self.log_file.write(f"Topic: {topic}\n")
        self.log_file.write(f"Started: {self.created_at}\n\n")
        self.log_file.flush()
    
    def add_exchange(self, speaker: str, text: str, is_interrupt: bool = False,
                     interrupt_style: str = None, vox_flub: dict = None):
        """Add a new dialogue exchange to the transcript."""
        # Look up voice config for this speaker
        char = ALL_CHARACTERS.get(speaker)
        voice_info = {
            "voice": char.voice,
            "rate": char.rate,
            "pitch": char.pitch,
        } if char else {}
        
        exchange = {
            "index": len(self.exchanges),
            "speaker": speaker,
            "text": text,
            "is_interrupt": is_interrupt,
            "interrupt_style": interrupt_style,   # savage/mock/question/agree
            "vox_flub": vox_flub,                 # {wrong_name, correct_name} or None
            "voice": voice_info,
            "audio_file": None,   # filled by Phase 4 (TTS generation)
        }
        self.exchanges.append(exchange)
        
        # Append to raw log
        if is_interrupt:
            style_tag = f"[{interrupt_style}]" if interrupt_style else ""
            marker = f"⚡INTERRUPT{style_tag} "
        else:
            marker = ""
        self.log_file.write(f"[{marker}{speaker}] {text}\n\n")
        self.log_file.flush()
    
    def save(self) -> Path:
        """Save complete transcript in JSON + Markdown formats."""
        # === JSON (machine-readable) ===
        data = {
            "episode_id": self.episode_id,
            "topic": self.topic,
            "language": self.language,
            "created_at": self.created_at,
            "total_exchanges": len(self.exchanges),
            "interrupt_count": sum(1 for e in self.exchanges if e.get("is_interrupt")),
            "exchanges": self.exchanges,
        }
        json_path = self.output_dir / "transcript.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # === Markdown (human-readable) ===
        md_lines = [
            f"# {self.episode_id}",
            "",
            f"**Topic:** {self.topic}",
            f"**Language:** {self.language}",
            f"**Generated:** {self.created_at}",
            f"**Total exchanges:** {len(self.exchanges)}",
            f"**Interruptions:** {data['interrupt_count']}",
            "",
            "---",
            "",
        ]
        for ex in self.exchanges:
            if ex.get("is_interrupt"):
                style = ex.get("interrupt_style")
                icon = {"savage": "🔥", "mock": "😏", "question": "❓", "agree": "🤝"}.get(style, "")
                prefix = f"⚡ {icon} "
            else:
                prefix = ""
            md_lines.append(f"**{prefix}{ex['speaker']}:** {ex['text']}")
            md_lines.append("")
        
        md_path = self.output_dir / "transcript.md"
        md_path.write_text("\n".join(md_lines), encoding="utf-8")
        
        # Close log
        self.log_file.write(f"\n=== Done. Total: {len(self.exchanges)} exchanges ===\n")
        self.log_file.close()
        
        return json_path
