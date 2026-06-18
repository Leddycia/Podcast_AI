# AI Debates — Multi-Agent Podcast Generator

A Python system that orchestrates 4 real AI models (Claude, GPT, Gemini, Grok) into a dramatic debate podcast, then converts the transcript into a fully produced **audio episode** with synchronized lip-sync and a **3D Blender video render**.

Each AI plays a dramatized character:
- **CLAUDIO** (Claude Sonnet 4.6) — the smart casual analyst
- **CHATTY** (GPT-4o-mini) — the fence-sitting diplomat
- **GEMI** (Gemini 2.5 Flash) — the data queen
- **GRON** (Grok) — the chaos provocateur
- **VOX** (Claude Sonnet 4.6, narrator) — the dramatic YouTube-style narrator

---

## Pipeline Overview

```
Phase 1 → Transcript generation (multi-agent debate)
Phase 2 → TTS audio generation (edge-tts / ElevenLabs)
Phase 3 → Lip-sync (Rhubarb Lip Sync)
Phase 4 → 3D video render (Blender)
```

```
python run.py              →  episodes/<id>/transcript.json + transcript.md
python generate_audio.py   →  episodes/<id>/audio/full_episode.mp3 + subtitles.srt
lipsync_pipeline/          →  Rhubarb lip-sync data per character
blender_scripts/           →  Blender 3D scene setup, animation & render
```

---

## Setup (one-time)

### 1. Get your 4 API keys

| API | Where | Cost |
|---|---|---|
| **Anthropic Claude** | https://console.anthropic.com/settings/keys | Add ~$5 credit |
| **OpenAI** | https://platform.openai.com/api-keys | Add ~$5 credit |
| **Google Gemini** | https://aistudio.google.com/apikey | **FREE** (1500 req/day) |
| **xAI Grok** | https://console.x.ai/ | Free tier or $5 credit |

> **Total cost: ~$10 one-time**. Each episode costs ~$0.10–0.20 in API fees.

### 2. Configure your `.env`

```powershell
# Copy the template
Copy-Item .env.example .env

# Then open .env and paste your 4 real keys
notepad .env
```

### 3. Install Python dependencies

```powershell
pip install -r requirements.txt
```

> **Note:** `pydub` (audio pipeline) requires **ffmpeg** installed on the system.
> ```powershell
> winget install ffmpeg
> ```
> Or download from https://www.gyan.dev/ffmpeg/builds/ and add the `bin/` folder to your PATH.

---

## Phase 1 — Generate the transcript

### Generate the default episode

```powershell
python run.py
```

### List available topics

```powershell
python run.py --list-topics
```

### Specify a topic or number of rounds

```powershell
python run.py --topic marvel-vs-dc
python run.py --topic messi-vs-ronaldo --rounds 4
python run.py --topic big-three-goat --seed 42   # reproducible run
```

### Output

Files are saved in `episodes/<topic-id>/`:
| File | Description |
|---|---|
| `transcript.json` | Structured data (used by audio pipeline) |
| `transcript.md` | Human-readable review |
| `raw_log.txt` | Full debug log |

---

## Phase 2 — Generate audio

Once a transcript exists, generate the full audio episode:

```powershell
python generate_audio.py --episode big-three-worst-arcs
python generate_audio.py --episode big-three-worst-arcs --skip-existing  # resume mode
python generate_audio.py --list-episodes
```

### Output

Files are saved in `episodes/<topic-id>/audio/`:
| File | Description |
|---|---|
| `per_line/000_VOX.mp3`, `001_CLAUDIO.mp3`, … | One MP3 per exchange line |
| `segments/00_intro.mp3`, `01_round_1.mp3`, … | Per-round segments |
| `full_episode.mp3` | Complete episode audio |
| `subtitles.srt` | TikTok/YouTube-ready subtitles |

> The TTS engine supports both **edge-tts** (free) and **ElevenLabs** (premium).
> See `audio_pipeline/tts_engine.py` and `audio_pipeline/tts_engine_elevenlabs.py`.

---

## Phase 3 — Lip-sync (Rhubarb)

The `lipsync_pipeline/` scripts prepare audio and run [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync) to generate per-character mouth shape data:

```powershell
# Prepare audio per character
python lipsync_pipeline/prepare_audio_for_rhubarb.py --episode big-three-worst-arcs

# Run Rhubarb on each character's audio
python lipsync_pipeline/run_rhubarb.py --episode big-three-worst-arcs

# Build master audio track with proper silence during VOX
python lipsync_pipeline/build_master_audio.py --episode big-three-worst-arcs
```

---

## Phase 4 — 3D Blender render

The `blender_scripts/` directory contains Blender Python scripts to build and render a 3D debate scene with animated avatars:

| Script | Purpose |
|---|---|
| `build_set.py` | Build the 3D debate stage (table, chairs, décor) |
| `setup_scene.py` | Configure cameras, lighting, render settings |
| `apply_lipsync.py` | Apply Rhubarb lip-sync data to avatar shape keys |
| `apply_body_animation.py` | Apply gesture/body animations per character |
| `apply_orchestration.py` | Orchestrate all animations for the full episode timeline |
| `render_episode.py` | Final render of the full episode |
| `enhance_decor.py` | Add polished set decoration (background, props) |
| `apply_anime_backdrop.py` | Apply animated anime-style backdrop |

Run these scripts from inside Blender's scripting panel or via:
```powershell
blender --background --python blender_scripts/render_episode.py
```

---

## Project structure

```
podcast/
├── .env                      # Your API keys (NEVER commit!)
├── .env.example              # Template
├── requirements.txt          # Python dependencies
├── README.md                 # This file
├── config.py                 # Characters + topics catalog
├── run.py                    # Entry point: Phase 1 transcript generation
├── generate_audio.py         # Entry point: Phase 2 audio pipeline
├── orchestrator.py           # Multi-agent debate orchestration (v3)
├── director.py               # Dynamic speaker ordering + interruption logic
├── transcript_manager.py     # Saves dialogue to JSON/MD
│
├── prompts/                  # System prompts for each character
│   ├── claudio.md
│   ├── chatty.md
│   ├── gemi.md
│   ├── gron.md
│   └── vox.md
│
├── agents/                   # AI provider wrappers
│   ├── base_agent.py         # Abstract base
│   ├── anthropic_agent.py    # Claude API (CLAUDIO + VOX)
│   ├── openai_agent.py       # ChatGPT API (CHATTY)
│   ├── gemini_agent.py       # Gemini API (GEMI, FREE)
│   └── xai_agent.py          # Grok API (GRON)
│
├── audio_pipeline/           # Phase 2: TTS + audio assembly + subtitles
│   ├── tts_engine.py         # edge-tts based TTS engine
│   ├── tts_engine_elevenlabs.py  # ElevenLabs alternative
│   ├── assembler.py          # Merges per-line MP3s into segments/full episode
│   └── subtitles.py          # Generates .srt subtitle file
│
├── lipsync_pipeline/         # Phase 3: Rhubarb lip-sync scripts
│   ├── prepare_audio_for_rhubarb.py
│   ├── run_rhubarb.py
│   ├── build_master_audio.py
│   ├── combine_jpeg_to_mp4.py
│   └── clean_empty_frames.py
│
├── blender_scripts/          # Phase 4: 3D scene setup + render (41 scripts)
│   ├── build_set.py
│   ├── apply_lipsync.py
│   ├── apply_body_animation.py
│   ├── apply_orchestration.py
│   ├── render_episode.py
│   └── … (see blender_scripts/ for the full list)
│
├── blender_assets/           # 3D assets (avatars, props, backgrounds)
├── episodes/                 # Generated episodes (gitignored)
│   └── <topic-id>/
│       ├── transcript.json
│       ├── transcript.md
│       ├── subtitles.srt
│       └── audio/
│           ├── per_line/
│           ├── segments/
│           └── full_episode.mp3
└── archives/                 # Old versions / backups
```

---

## Available topics

| ID | Debate question |
|---|---|
| `big-three-worst-arcs` | What's the worst arc of each Big Three anime? |
| `big-three-goat` | Which Big Three anime is actually the GOAT? |
| `marvel-vs-dc` | Marvel vs DC: settled once and for all. |
| `messi-vs-ronaldo` | Messi vs Ronaldo: who's the real GOAT? |

Add new topics by editing `config.py`:

```python
"your-topic-id": {
    "title": "Your Topic Title",
    "question": "The debate question?",
    "context": "Brief context for the AIs.",
    "opening_instruction": "CLAUDIO, do this for your opening...",
},
```

Then run: `python run.py --topic your-topic-id`

---

## Orchestrator mechanics

The debate engine (`orchestrator.py` + `director.py`) implements several dynamics that make each episode unique:

- **Dynamic speaker ordering** — next speaker is chosen by weighted probability:
  - 8× boost if called out by name in the last message
  - 1.5× recency bonus if not spoken in last 3 turns
  - 0.1× penalty for the last speaker (avoids repetition)
  - 1.8× underdog boost for the least-spoken character
  - 1.3× chaos bonus for GRON
- **Episode-wide chaos modifier** — a random multiplier (0.8–1.2) applied to all interruption rates at the start of each episode (`very calm` → `very chaotic`)
- **Interruption system** — base rates of 20% / 40% / 60% per round (escalating), with 4 interrupt styles:
  - 🔥 `savage` — brutal roast (55% weight)
  - 😏 `mock` — sarcastic fake agreement (20%)
  - ❓ `question` — sarcastic question (15%)
  - 🤝 `agree` — unexpected genuine agreement (10%)
- **Stacked interruptions** — 15% chance a second character interrupts right after the first
- **VOX live flubs** — 5% chance per transition that VOX slips a character's name on air and self-corrects (adds live-radio realism), with a 50% chance the next speaker reacts to the slip

---

## Adjusting characters

Want to tweak a personality? Edit the corresponding `.md` file in `prompts/`:
- `prompts/claudio.md` — make CLAUDIO more/less philosophical
- `prompts/gron.md` — make GRON more/less savage
- etc.

Character voices (edge-tts) are configured in `config.py`:

| Character | Voice | Style |
|---|---|---|
| CLAUDIO | `en-US-ChristopherNeural` | Slow, gravitas |
| CHATTY | `en-US-AndrewMultilingualNeural` | Smooth, eager |
| GEMI | `en-US-AriaNeural` | Fast, clinical |
| GRON | `en-US-DavisNeural` | Deep, menacing |
| VOX | `en-US-TonyNeural` | Energetic, dramatic |

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'anthropic'`**
→ Run `pip install -r requirements.txt`

**`Missing or unconfigured API keys`**
→ Your `.env` file isn't filled in. Replace all `REPLACE_ME` with your real keys.

**`AuthenticationError` from any API**
→ Check that the key is correct and not expired. Also check your account has credit (for paid APIs).

**`ffmpeg not found`**
→ Install ffmpeg: `winget install ffmpeg`, then restart PowerShell.

**A character keeps saying its name as a prefix**
→ The `_clean_response()` method should strip this, but if a model is stubborn, edit its prompt in `prompts/<name>.md` and emphasize the no-name-prefix rule.

**Audio pipeline generates silence or choppy audio**
→ Make sure `pydub` and `ffmpeg` are correctly installed and that the per-line MP3s in `audio/per_line/` all exist. Use `--skip-existing` to resume.
