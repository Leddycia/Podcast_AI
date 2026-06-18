"""
TTS engine — ElevenLabs (Starter plan). v3.

Drop-in replacement for the previous OpenAI gpt-4o-mini-tts engine.
Same external API: `synthesize_line(text, character, output_path)`.

Per-character voice + voice-settings tuned to personalities:
- CLAUDIO  → Eric      (middle-aged male with gravitas)
- CHATTY   → Sam       (casual male fence-sitter)
- GEMI     → Charlotte (distinctive soft female data queen)
- GRON     → Roger     (confident male provocateur, swagger)
- VOX      → Bill      (older male storyteller-narrator)

Style values kept low (0.15-0.30) to avoid theatrical AI feel.
To browse and pick other voices: https://elevenlabs.io/voice-library

Model: eleven_multilingual_v2 (highest quality, 1 credit/char).

Standalone test mode: `python tts_engine.py` → generates one MP3 per
character in ./test_tts_output/ so you can audition the voices before
regenerating a full episode.
"""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

try:
    from elevenlabs.client import ElevenLabs
    from elevenlabs import VoiceSettings
except ImportError:
    print("❌ elevenlabs package not installed.")
    print("   Run: pip install elevenlabs")
    sys.exit(1)


# ============================================================
# CONFIG
# ============================================================

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
if not ELEVENLABS_API_KEY:
    raise RuntimeError(
        "ELEVENLABS_API_KEY missing in .env. Add it like:\n"
        '    ELEVENLABS_API_KEY="sk_..."'
    )

MODEL_ID = "eleven_multilingual_v2"
OUTPUT_FORMAT = "mp3_44100_128"   # 128kbps stereo MP3 at 44.1kHz

# ElevenLabs voice IDs — v8: USER-PICKED from the community Voice Library.
# GEMI and GRON were exhausted from the default pool; user browsed and
# chose these directly. Settings kept aligned to character:
#  - GEMI: max-naturalness settings (low style, high stability)
#  - GRON: extreme-punch settings (low stability, high style) — intonation
#    was validated as OK in v6, only the voice itself changes here.
VOICE_PER_CHARACTER = {
    "CLAUDIO": "cjVigY5qzO86Huf0OWal",   # Eric           — middle-aged male, gravitas
    "CHATTY":  "yoZ06aMxZJJ28mfd3POQ",   # Sam            — casual young male
    "GEMI":    "thfYL0Elyru2qqTtNQsE",   # USER-PICKED v3 — community voice
    "GRON":    "gUU37agQvEpxeWrZUIMk",   # USER-PICKED    — community voice
    "VOX":     "pqHfZKP75CvOlQylNhV4",   # Bill           — older male storyteller
}
# To swap any voice yourself: browse https://elevenlabs.io/voice-library
# Find a voice you like → click "..." → "Copy voice ID" → paste above.

# Per-character voice settings — v3: lowered `style` further (0.10-0.30)
# for maximum naturalness. The `style` parameter is the single biggest
# trigger of the "this sounds AI" feel — keeping it low forces the model
# to read more conversationally rather than perform.
VOICE_SETTINGS_PER_CHARACTER = {
    # Smart analyst — calm, controlled, very natural
    "CLAUDIO": VoiceSettings(
        stability=0.55, similarity_boost=0.75, style=0.15, use_speaker_boost=True
    ),
    # Casual fence-sitter — relaxed
    "CHATTY": VoiceSettings(
        stability=0.50, similarity_boost=0.70, style=0.20, use_speaker_boost=True
    ),
    # Data queen — naturalness-maxed settings (v7): very low style, high
    # stability, high similarity. Forces the voice to read plainly like
    # a real person, not perform. Last attempt at fixing "too AI" feel.
    "GEMI": VoiceSettings(
        stability=0.65, similarity_boost=0.85, style=0.05, use_speaker_boost=True
    ),
    # Chaos provocateur — EXTREME settings to force the voice out of its
    # default calm recording. Very low stability = wild variability,
    # very high style = maximum performative range. This is the ceiling
    # of what we can push a default-library voice to do.
    "GRON": VoiceSettings(
        stability=0.20, similarity_boost=0.65, style=0.80, use_speaker_boost=True
    ),
    # Old storyteller narrator — measured, gravitas
    "VOX": VoiceSettings(
        stability=0.55, similarity_boost=0.80, style=0.25, use_speaker_boost=True
    ),
}

DEFAULT_SETTINGS = VoiceSettings(
    stability=0.5, similarity_boost=0.75, style=0.5, use_speaker_boost=True
)

# ============================================================
# CLIENT
# ============================================================

_client = ElevenLabs(api_key=ELEVENLABS_API_KEY)


# ============================================================
# PUBLIC API
# ============================================================

def synthesize_line(text, character, output_path, max_retries=3):
    """
    Generate an MP3 for one line of dialogue.

    Args:
        text:        the line content (str)
        character:   "CLAUDIO" | "CHATTY" | "GEMI" | "GRON" | "VOX"
        output_path: where to save the MP3 (Path or str)
        max_retries: retries on transient errors (network, 5xx, etc.)

    Returns:
        Path to the generated MP3.
    """
    character = character.upper().strip()
    voice_id = VOICE_PER_CHARACTER.get(character)
    if not voice_id:
        raise ValueError(
            f"Unknown character: {character}. "
            f"Known: {list(VOICE_PER_CHARACTER)}"
        )

    settings = VOICE_SETTINGS_PER_CHARACTER.get(character, DEFAULT_SETTINGS)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    last_error = None
    for attempt in range(max_retries):
        try:
            audio_iter = _client.text_to_speech.convert(
                voice_id=voice_id,
                model_id=MODEL_ID,
                text=text,
                voice_settings=settings,
                output_format=OUTPUT_FORMAT,
            )
            with open(output_path, "wb") as f:
                for chunk in audio_iter:
                    if chunk:
                        f.write(chunk)
            return output_path

        except Exception as e:
            last_error = e
            msg = str(e).lower()
            # Don't retry on auth/quota — fix the underlying problem first.
            if any(t in msg for t in ("401", "402", "quota", "payment", "unauthorized")):
                raise
            wait = 2 ** attempt
            print(f"    ⚠️  Attempt {attempt + 1}/{max_retries} failed: "
                  f"{e}. Retrying in {wait}s...")
            time.sleep(wait)

    raise last_error if last_error else RuntimeError("synthesize_line failed")


# Aliases so this is a drop-in for various calling conventions.
synthesize = synthesize_line
generate_line = synthesize_line


# ============================================================
# CLASS WRAPPER — for backward compatibility with code expecting
# `from audio_pipeline.tts_engine import TTSEngine`
# ============================================================

class TTSEngine:
    """
    Class wrapper for the ElevenLabs functional API.
    Maintains backward compatibility with calling code that uses a class.
    """

    # Expose config as class attributes (some callers may read these)
    VOICE_PER_CHARACTER = VOICE_PER_CHARACTER
    VOICE_SETTINGS_PER_CHARACTER = VOICE_SETTINGS_PER_CHARACTER
    MODEL_ID = MODEL_ID
    OUTPUT_FORMAT = OUTPUT_FORMAT

    def __init__(self, episode_id=None, episode_dir=None, output_dir=None, *args, **kwargs):
        """Accept any init signature for backward compatibility.

        Optional kwargs (any are accepted):
            episode_id:  e.g. 'big-three-worst-arcs' — used to derive output path
            episode_dir: full path to the episode dir
            output_dir:  full path to where per-line MP3s should go
        """
        self._episode_id = episode_id
        self._episode_dir = Path(episode_dir) if episode_dir else None
        self._output_dir = Path(output_dir) if output_dir else None

    def set_episode(self, episode_id):
        """Allow caller to set the current episode after init."""
        self._episode_id = episode_id
        return self

    # The core method — many possible names to maximize compatibility
    def synthesize(self, text, character, output_path, **kwargs):
        return synthesize_line(text, character, output_path, **kwargs)

    # Aliases (all point to the same underlying call)
    synthesize_line = synthesize
    generate = synthesize
    generate_line = synthesize
    generate_audio = synthesize
    speak = synthesize
    say = synthesize
    tts = synthesize

    def list_voices(self):
        return list_voices()

    def check_quota(self):
        return check_quota()

    def get_voice_id(self, character):
        return VOICE_PER_CHARACTER.get(character.upper())

    # ============================================================
    # ASYNC BATCH METHOD — called by generate_audio.py
    # ============================================================

    async def generate_all(self, exchanges, skip_existing=False, output_dir=None):
        """
        Generate per-line MP3s for a list of exchanges.

        Args:
            exchanges: list of dicts. Each dict should contain at least a
                       'speaker' (or 'character') and 'text' (or 'content').
                       Optional flags: 'interrupt'/'is_interrupt', 'index'/'id'.
            skip_existing: if True, skip lines whose target MP3 already exists.
            output_dir: where to write per-line MP3s. If None, inferred from
                       the engine's stored episode_dir or a sensible default.

        Returns:
            list of Path (or None for failed lines), in input order.
        """
        import asyncio

        # Figure out where to save MP3s.
        if output_dir is None:
            output_dir = getattr(self, "_output_dir", None)
        if output_dir is None:
            episode_id = getattr(self, "_episode_id", None)
            if episode_id:
                output_dir = Path("episodes") / episode_id / "audio" / "per_line"
            else:
                # Default fallback — most projects put audio under episodes/<id>/audio/per_line
                output_dir = Path("episodes") / "current" / "audio" / "per_line"

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        paths = []
        ok_count = 0
        fail_count = 0
        skip_count = 0

        for i, ex in enumerate(exchanges):
            # Field-name flexibility for the exchange dict
            speaker = (ex.get("speaker") or ex.get("character")
                       or ex.get("voice") or "").upper().strip()
            text = (ex.get("text") or ex.get("content")
                    or ex.get("line") or ex.get("dialogue") or "").strip()
            is_int = bool(ex.get("interrupt") or ex.get("is_interrupt")
                          or ex.get("interrupting"))
            line_idx = ex.get("index", ex.get("id", i))
            try:
                line_idx = int(line_idx)
            except (TypeError, ValueError):
                line_idx = i

            if not text or not speaker:
                print(f"  [{i:03d}] ⚠️  skipped — missing speaker or text")
                paths.append(None)
                fail_count += 1
                continue

            suffix = "_INT" if is_int else ""
            filename = f"{line_idx:03d}_{speaker}{suffix}.mp3"
            out_path = output_dir / filename

            if skip_existing and out_path.exists() and out_path.stat().st_size > 0:
                print(f"  [{line_idx:03d}] {speaker:<8} ⏭️  (already exists)")
                paths.append(out_path)
                skip_count += 1
                continue

            preview = (text[:55] + "...") if len(text) > 58 else text
            print(f"  [{line_idx:03d}] {speaker:<8} \"{preview}\"",
                  end=" ", flush=True)
            try:
                # Run blocking ElevenLabs call in a thread so we don't block
                # the event loop (lets other async work proceed).
                await asyncio.to_thread(synthesize_line, text, speaker, out_path)
                print("✅")
                paths.append(out_path)
                ok_count += 1
            except Exception as e:
                print(f"❌ {e}")
                paths.append(None)
                fail_count += 1

        print(f"\n  Summary — OK: {ok_count}, Skipped: {skip_count}, Failed: {fail_count}")
        return paths


def list_voices():
    """List all voices on this account (utility, not used by the pipeline)."""
    return _client.voices.get_all().voices


def check_quota():
    """Return subscription info (best-effort, API name varies by SDK)."""
    for attempt in (
        lambda: _client.user.get_subscription(),
        lambda: _client.user.subscription.get(),
        lambda: _client.subscription.get(),
    ):
        try:
            sub = attempt()
            return {
                "tier": getattr(sub, "tier", "?"),
                "used": getattr(sub, "character_count", 0),
                "limit": getattr(sub, "character_limit", 0),
            }
        except Exception:
            continue
    return None


# ============================================================
# STANDALONE TEST MODE
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("🎙️  ElevenLabs TTS Engine — voice audition test")
    print("=" * 60)
    print(f"Model: {MODEL_ID}")
    print(f"Output format: {OUTPUT_FORMAT}")

    quota = check_quota()
    if quota:
        used, limit = quota["used"], quota["limit"]
        remaining = limit - used
        print(f"Account: {quota['tier']}  —  "
              f"{remaining:,} / {limit:,} credits remaining "
              f"({used:,} used)")
    print()

    out_dir = Path("test_tts_output")
    out_dir.mkdir(exist_ok=True)

    test_lines = {
        "CLAUDIO": "Look, the real take is that the Soul Society arc was peak storytelling. "
                   "Everything after the Quincy invasion just feels rushed.",
        "CHATTY":  "I mean, both sides kinda have a point here. I'm not gonna lie, "
                   "I see what you're saying.",
        "GEMI":    "Based on the data, the Wano arc averaged four-point-two million "
                   "viewers per episode globally. That's not a fluke.",
        "GRON":    "OH COME ON. Anyone defending the Naruto filler arcs is "
                   "STRAIGHT UP lying to themselves — it's a wasteland and "
                   "y'all know it!! Stop the cap!!",
        "VOX":     "And we're back. Four AIs, one debate, and somebody's about to be "
                   "very, very wrong.",
    }

    total_chars = 0
    for char, line in test_lines.items():
        out_file = out_dir / f"test_{char}.mp3"
        total_chars += len(line)
        print(f"  🎙️  {char:<8}", end=" ", flush=True)
        t0 = time.time()
        try:
            synthesize_line(line, char, out_file)
            dt = time.time() - t0
            size_kb = out_file.stat().st_size / 1024
            print(f"✅ {len(line):3d} chars → {size_kb:5.0f} KB  ({dt:.1f}s)")
        except Exception as e:
            print(f"❌ {e}")

    print(f"\n📊 Credits used by this test: ~{total_chars:,}")
    print(f"📁 MP3 files saved in: {out_dir.resolve()}")
    print("\nListen to each file to validate the voices, then run "
          "generate_audio.py to regenerate the full episode.")
