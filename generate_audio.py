"""
Entry point: generate audio for a podcast episode from its transcript.json.

Usage:
    python generate_audio.py --episode big-three-worst-arcs
    python generate_audio.py --episode big-three-worst-arcs --skip-existing
    python generate_audio.py --list-episodes

What it produces in episodes/<id>/audio/:
    - per_line/000_VOX.mp3, 001_CLAUDIO.mp3, ...    (one per exchange)
    - segments/00_intro.mp3, 01_round_1.mp3, ...    (per round)
    - full_episode.mp3                              (everything combined)
    - subtitles.srt                                 (TikTok/YouTube-ready)
"""

import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path

# Load .env BEFORE importing audio_pipeline (which may need API keys)
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

from audio_pipeline import TTSEngine, AudioAssembler, SubtitleWriter


console = Console()


def check_ffmpeg() -> bool:
    """Verify ffmpeg is installed and reachable."""
    if shutil.which("ffmpeg") is None:
        console.print(Panel(
            "[bold red]❌ ffmpeg not found in PATH[/]\n\n"
            "pydub needs ffmpeg to read/write MP3 files.\n\n"
            "[bold]Windows install options:[/]\n"
            "  • [cyan]winget install ffmpeg[/]\n"
            "  • Or download: https://www.gyan.dev/ffmpeg/builds/\n"
            "    then add the bin/ folder to your PATH\n\n"
            "After installing, restart PowerShell and try again.",
            border_style="red",
        ))
        return False
    return True


def list_episodes():
    """Print available episodes with transcripts."""
    episodes_dir = Path("episodes")
    if not episodes_dir.exists():
        console.print("[red]No episodes/ folder found.[/]")
        return
    
    found = []
    for ep_dir in sorted(episodes_dir.iterdir()):
        if not ep_dir.is_dir():
            continue
        transcript = ep_dir / "transcript.json"
        if transcript.exists():
            try:
                data = json.loads(transcript.read_text(encoding="utf-8"))
                found.append((ep_dir.name, data.get("topic", "?"),
                             data.get("total_exchanges", 0)))
            except Exception:
                pass
    
    if not found:
        console.print("[yellow]No episodes with transcripts found.[/]")
        return
    
    console.print("\n[bold cyan]Available episodes:[/]\n")
    for name, topic, n in found:
        console.print(f"  [bold]{name}[/]")
        console.print(f"    Topic: {topic}")
        console.print(f"    Exchanges: {n}\n")


async def generate_audio(episode_id: str, skip_existing: bool = False):
    """Run the full audio pipeline for one episode."""
    # === Locate transcript ===
    ep_dir = Path("episodes") / episode_id
    transcript_path = ep_dir / "transcript.json"
    
    if not transcript_path.exists():
        console.print(f"[red]❌ Transcript not found: {transcript_path}[/]")
        console.print("Run [cyan]python run.py --topic <id>[/] first to generate.")
        sys.exit(1)
    
    data = json.loads(transcript_path.read_text(encoding="utf-8"))
    exchanges = data["exchanges"]
    
    # === Header ===
    console.print(Panel.fit(
        f"[bold]AUDIO PIPELINE — Phase 4[/]\n\n"
        f"[bold]Episode:[/] {episode_id}\n"
        f"[bold]Topic:[/] {data.get('topic', '?')}\n"
        f"[bold]Exchanges:[/] {len(exchanges)}\n"
        f"[bold]Interruptions:[/] {data.get('interrupt_count', 0)}",
        border_style="cyan",
    ))
    
    # === Setup output dirs ===
    audio_root = ep_dir / "audio"
    per_line_dir = audio_root / "per_line"
    segments_dir = audio_root / "segments"
    per_line_dir.mkdir(parents=True, exist_ok=True)
    segments_dir.mkdir(parents=True, exist_ok=True)
    
    # === STEP 1: Generate per-line MP3s ===
    console.print(f"\n[bold cyan]── STEP 1/4: Per-exchange TTS ──[/]")
    tts = TTSEngine(output_dir=per_line_dir)
    line_paths = await tts.generate_all(exchanges, skip_existing=skip_existing)
    
    # === STEP 2: Build round segments ===
    console.print(f"[bold cyan]── STEP 2/4: Round segments ──[/]")
    assembler = AudioAssembler(
        exchanges=exchanges,
        audio_paths=line_paths,
        output_dir=segments_dir,
    )
    segment_paths = assembler.build_segments()
    
    # === STEP 3: Build full episode ===
    console.print(f"\n[bold cyan]── STEP 3/4: Full episode ──[/]")
    full_path = assembler.build_full_episode(filename="full_episode.mp3")
    # Move full_episode out of segments/, place at audio/ root
    final_full = audio_root / "full_episode.mp3"
    if full_path != final_full:
        shutil.move(str(full_path), str(final_full))
    
    # === STEP 4: Generate SRT subtitles ===
    console.print(f"\n[bold cyan]── STEP 4/4: Subtitles (SRT) ──[/]")
    timeline = assembler.compute_timeline()
    srt_writer = SubtitleWriter(exchanges=exchanges, timeline=timeline)
    srt_path = srt_writer.write(ep_dir / "subtitles.srt")
    
    # === Summary ===
    total_duration_s = timeline[-1][1] / 1000 if timeline else 0
    
    console.print(Panel.fit(
        f"[bold green]✅ Audio pipeline complete![/]\n\n"
        f"📁 [bold]Output directory:[/] {ep_dir}/\n\n"
        f"📊 [bold]Generated:[/]\n"
        f"   • {len(line_paths)} per-line MP3s (audio/per_line/)\n"
        f"   • {len(segment_paths)} segment MP3s (audio/segments/)\n"
        f"   • full_episode.mp3 ({total_duration_s:.1f}s = {total_duration_s/60:.1f} min)\n"
        f"   • subtitles.srt\n\n"
        f"🎧 Listen to: [cyan]{final_full}[/]\n"
        f"📝 Subtitles: [cyan]{srt_path}[/]",
        border_style="green",
    ))


def main():
    parser = argparse.ArgumentParser(
        description="Generate audio from a transcript JSON."
    )
    parser.add_argument(
        "--episode", type=str, default=None,
        help="Episode ID (folder name in episodes/)"
    )
    parser.add_argument(
        "--skip-existing", action="store_true",
        help="Skip exchanges whose MP3 already exists (resume mode)"
    )
    parser.add_argument(
        "--list-episodes", action="store_true",
        help="List available episodes with transcripts"
    )
    
    args = parser.parse_args()
    
    if args.list_episodes:
        list_episodes()
        return
    
    if not args.episode:
        console.print("[red]❌ Missing --episode argument.[/]")
        console.print("Use [cyan]--list-episodes[/] to see what's available.")
        sys.exit(1)
    
    if not check_ffmpeg():
        sys.exit(1)
    
    asyncio.run(generate_audio(args.episode, skip_existing=args.skip_existing))


if __name__ == "__main__":
    main()
