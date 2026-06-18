"""
Orchestrator v3: dynamic ordering + RANDOMIZED interruptions.

KEY DIFFERENCES vs v2:
  - Episode chaos modifier displayed at startup
  - Interruption rate per round shows effective (chaos-adjusted) rate
  - Each interruption has a STYLE: savage / mock / question / agree
  - 15% chance of stacked (double) interruption
  - GRON's interrupter dominance reduced (1.8x vs 3x previously)
"""

import random
from typing import Optional
from rich.console import Console
from rich.panel import Panel

from config import CLAUDIO, CHATTY, GEMI, GRON, VOX, EPISODE_TOPICS, EPISODE_DEFAULTS
from agents import AnthropicAgent, OpenAIAgent, GeminiAgent, XAIAgent
from transcript_manager import TranscriptManager
from director import DebateDirector


console = Console()

SPEAKER_COLORS = {
    "VOX": "magenta",
    "CLAUDIO": "yellow",
    "CHATTY": "green",
    "GEMI": "blue",
    "GRON": "red",
}

MAIN_EXCHANGES_PER_ROUND = 4


# Emoji icons for each interrupt style (for terminal feedback)
INTERRUPT_STYLE_ICONS = {
    "savage": "🔥",
    "mock": "😏",
    "question": "❓",
    "agree": "🤝",
}


# ==========================================
# VOX FLUB CONFIG (very rare on-air name slip)
# ==========================================
# Probability per eligible VOX call (transitions + outro, NOT intro)
# Default 5% → roughly 1 episode in 7 has at least one flub
# Adjust here to tune rarity (lower = rarer)
VOX_FLUB_PROBABILITY = 0.05

# When a flub happens, probability the next speaker reacts to it
# Default 50% → flub gets ignored half the time (creates "did no one notice?" moments)
VOX_REACTION_PROBABILITY = 0.5


class EpisodeOrchestrator:
    """Orchestrates multi-agent debate with dynamic ordering + randomized interruptions."""
    
    def __init__(
        self,
        topic_id: str,
        rounds: Optional[int] = None,
        seed: Optional[int] = None,
    ):
        if topic_id not in EPISODE_TOPICS:
            raise ValueError(f"Unknown topic: '{topic_id}'")
        
        self.topic_id = topic_id
        self.topic_data = EPISODE_TOPICS[topic_id]
        self.rounds = rounds or EPISODE_DEFAULTS["rounds"]
        
        # Initialize director early so we can show the chaos mod in the header
        self.director = DebateDirector(
            all_speakers=["CLAUDIO", "CHATTY", "GEMI", "GRON"],
            seed=seed,
        )
        
        # Header
        rate_preview = " → ".join(
            f"{int(self.director.effective_interrupt_rate(r)*100)}%"
            for r in range(1, self.rounds + 1)
        )
        console.print(Panel.fit(
            f"[bold]AI DEBATES — Episode Generator v3[/]\n\n"
            f"[bold]Topic:[/] {self.topic_data['question']}\n"
            f"[bold]Episode ID:[/] {topic_id}\n"
            f"[bold]Rounds:[/] {self.rounds}\n"
            f"[bold]Mode:[/] Dynamic + Randomized Interruptions\n"
            f"[bold]Chaos modifier:[/] {self.director.chaos_mod:.2f} "
            f"({self.director.chaos_label()})\n"
            f"[bold]Interrupt rates:[/] {rate_preview}"
            + (f"\n[bold]Seed:[/] {seed}" if seed is not None else ""),
            border_style="cyan",
        ))
        
        # Initialize agents
        console.print("\n[bold cyan]Initialisation des agents...[/]")
        self.claudio = AnthropicAgent(CLAUDIO)
        console.print("  ✅ CLAUDIO (Claude Sonnet 4.6)")
        self.chatty = OpenAIAgent(CHATTY)
        console.print("  ✅ CHATTY (GPT-4o-mini, anti-repetition mode)")
        self.gemi = GeminiAgent(GEMI)
        console.print("  ✅ GEMI (Gemini 2.5 Flash)")
        self.gron = XAIAgent(GRON)
        console.print("  ✅ GRON (Grok-4.3)")
        self.vox = AnthropicAgent(VOX)
        console.print("  ✅ VOX (Claude Sonnet 4.6)\n")
        
        self.agents = {
            "CLAUDIO": self.claudio,
            "CHATTY": self.chatty,
            "GEMI": self.gemi,
            "GRON": self.gron,
        }
        
        self.transcript = TranscriptManager(
            episode_id=topic_id,
            topic=self.topic_data["question"],
            language=EPISODE_DEFAULTS["language"],
        )
        
        # Tracking
        self.speaker_history = []
        self.speak_counts = {name: 0 for name in self.agents.keys()}
        self.interrupt_style_counts = {style: 0 for style in INTERRUPT_STYLE_ICONS}
        
        # VOX flub state: when a flub happens AND next speaker is set to react,
        # this holds {"wrong_name": ..., "correct_name": ...} until consumed
        # by the next _main_prompt() call (one-shot).
        self._pending_vox_flub = None
        self.vox_flub_count = 0  # episode-level stat
    
    # ==========================================
    # Main run with crash-safe wrapper
    # ==========================================
    
    def run(self):
        try:
            return self._run()
        except Exception as e:
            console.print(f"\n[bold red]❌ Run interrupted:[/] {type(e).__name__}: {e}")
            try:
                json_path = self.transcript.save()
                console.print(f"[bold yellow]💾 Partial transcript saved: {json_path}[/]")
                console.print(f"[yellow]Generated {len(self.transcript.exchanges)} exchanges.[/]")
            except Exception as save_err:
                console.print(f"[red]Could not save partial transcript: {save_err}[/]")
            raise
    
    def _run(self):
        # === VOX intro ===
        console.print("[bold magenta]── VOX (Intro) ──[/]")
        intro = self.vox.respond(self._vox_intro_prompt())
        self._record("VOX", intro)
        
        # === CLAUDIO opens ===
        console.print("\n[bold yellow]── CLAUDIO (Opening) ──[/]")
        opening = self.claudio.respond(self._claudio_opening_prompt(intro))
        self._record("CLAUDIO", opening)
        self._track_main_speaker("CLAUDIO")
        
        last_speaker = "CLAUDIO"
        last_message = opening
        
        # === Dynamic rounds ===
        for round_num in range(1, self.rounds + 1):
            effective_rate = self.director.effective_interrupt_rate(round_num)
            console.print(
                f"\n[bold cyan]═══ ROUND {round_num}/{self.rounds} "
                f"(effective interrupt rate: {int(effective_rate*100)}%) ═══[/]"
            )
            
            for exchange_num in range(MAIN_EXCHANGES_PER_ROUND):
                # --- Pick next main speaker ---
                next_speaker = self.director.choose_next_speaker(
                    last_message=last_message,
                    last_speaker=last_speaker,
                    speaker_history=self.speaker_history,
                    speak_counts=self.speak_counts,
                )
                
                # Consume any pending VOX flub context (one-shot)
                flub_ctx_for_this_speaker = self._pending_vox_flub
                self._pending_vox_flub = None
                
                console.print(
                    f"\n[bold {SPEAKER_COLORS[next_speaker]}]── {next_speaker} ──[/]"
                )
                response = self.agents[next_speaker].respond(
                    self._main_prompt(
                        last_speaker, last_message, next_speaker,
                        vox_flub_ctx=flub_ctx_for_this_speaker,
                    )
                )
                self._record(next_speaker, response)
                self._track_main_speaker(next_speaker)
                
                last_speaker = next_speaker
                last_message = response
                original_speaker = next_speaker  # remember for stacked logic
                
                # --- First interruption? ---
                if self.director.should_interrupt(round_num):
                    interrupter_1 = self.director.choose_interrupter(
                        last_speaker=last_speaker,
                    )
                    if interrupter_1:
                        style_1 = self.director.choose_interrupt_type()
                        icon_1 = INTERRUPT_STYLE_ICONS[style_1]
                        console.print(
                            f"  [bold {SPEAKER_COLORS[interrupter_1]}]"
                            f"⚡ {interrupter_1} INTERRUPTS {icon_1} ({style_1})[/]"
                        )
                        interrupt_1_text = self.agents[interrupter_1].respond(
                            self._interrupt_prompt(last_speaker, last_message, style_1)
                        )
                        self._record(
                            interrupter_1, interrupt_1_text,
                            is_interrupt=True, interrupt_style=style_1,
                        )
                        self.interrupt_style_counts[style_1] += 1
                        
                        last_speaker = interrupter_1
                        last_message = interrupt_1_text
                        
                        # --- Stacked second interruption? ---
                        if self.director.should_stack_interrupt():
                            interrupter_2 = self.director.choose_interrupter(
                                last_speaker=interrupter_1,
                                exclude=[original_speaker],
                            )
                            if interrupter_2:
                                style_2 = self.director.choose_interrupt_type()
                                icon_2 = INTERRUPT_STYLE_ICONS[style_2]
                                console.print(
                                    f"  [bold {SPEAKER_COLORS[interrupter_2]}]"
                                    f"⚡⚡ {interrupter_2} STACKED INTERRUPT "
                                    f"{icon_2} ({style_2})[/]"
                                )
                                interrupt_2_text = self.agents[interrupter_2].respond(
                                    self._interrupt_prompt(interrupter_1, interrupt_1_text, style_2)
                                )
                                self._record(
                                    interrupter_2, interrupt_2_text,
                                    is_interrupt=True, interrupt_style=style_2,
                                )
                                self.interrupt_style_counts[style_2] += 1
                                
                                last_speaker = interrupter_2
                                last_message = interrupt_2_text
            
            # --- VOX transition between rounds ---
            if round_num < self.rounds and EPISODE_DEFAULTS["include_vox_transitions"]:
                console.print(f"\n[bold magenta]── VOX (Transition) ──[/]")
                
                flub_ctx = self._maybe_generate_vox_flub_context()
                if flub_ctx:
                    console.print(
                        f"  [italic yellow]🎭 VOX flub triggered: "
                        f"'{flub_ctx['wrong_name']}' → '{flub_ctx['correct_name']}'[/]"
                    )
                    transition = self.vox.respond(
                        self._vox_transition_prompt_with_flub(last_message, flub_ctx)
                    )
                    self._record("VOX", transition, vox_flub=flub_ctx)
                    self.vox_flub_count += 1
                    # 50/50: next speaker reacts to the slip or ignores it
                    if random.random() < VOX_REACTION_PROBABILITY:
                        self._pending_vox_flub = flub_ctx
                        console.print(
                            f"  [italic yellow]   → next speaker will react to the slip[/]"
                        )
                    else:
                        console.print(
                            f"  [italic dim]   → next speaker will ignore the slip[/]"
                        )
                else:
                    transition = self.vox.respond(
                        self._vox_transition_prompt(round_num, last_message)
                    )
                    self._record("VOX", transition)
        
        # === VOX outro ===
        if EPISODE_DEFAULTS["include_vox_outro"]:
            console.print(f"\n[bold magenta]── VOX (Outro) ──[/]")
            
            flub_ctx = self._maybe_generate_vox_flub_context()
            if flub_ctx:
                console.print(
                    f"  [italic yellow]🎭 VOX flub triggered (outro): "
                    f"'{flub_ctx['wrong_name']}' → '{flub_ctx['correct_name']}'[/]"
                )
                outro = self.vox.respond(
                    self._vox_outro_prompt_with_flub(last_message, flub_ctx)
                )
                self._record("VOX", outro, vox_flub=flub_ctx)
                self.vox_flub_count += 1
            else:
                outro = self.vox.respond(self._vox_outro_prompt(last_message))
                self._record("VOX", outro)
        
        # === Save + summary ===
        json_path = self.transcript.save()
        interrupt_count = sum(1 for e in self.transcript.exchanges if e.get("is_interrupt"))
        
        speak_summary = "\n".join(
            f"    • {n}: {c}" for n, c in self.speak_counts.items()
        )
        style_summary = "\n".join(
            f"    • {INTERRUPT_STYLE_ICONS[s]} {s}: {c}"
            for s, c in self.interrupt_style_counts.items() if c > 0
        ) or "    (none)"
        
        console.print(Panel.fit(
            f"[bold green]✅ Episode generated![/]\n\n"
            f"📁 Output: {json_path.parent}\n"
            f"📊 Total exchanges: {len(self.transcript.exchanges)}\n"
            f"⚡ Interruptions: {interrupt_count}\n"
            f"🎭 Chaos modifier: {self.director.chaos_mod:.2f} "
            f"({self.director.chaos_label()})\n"
            f"\n[bold]Main speaker distribution:[/]\n{speak_summary}\n"
            f"\n[bold]Interrupt styles used:[/]\n{style_summary}",
            border_style="green",
        ))
        return json_path
    
    # ==========================================
    # Tracking helpers
    # ==========================================
    
    def _track_main_speaker(self, name):
        self.speaker_history.append(name)
        if name in self.speak_counts:
            self.speak_counts[name] += 1
    
    def _record(self, speaker, text, is_interrupt=False, interrupt_style=None, vox_flub=None):
        kwargs = {"is_interrupt": is_interrupt, "interrupt_style": interrupt_style}
        if vox_flub is not None:
            kwargs["vox_flub"] = vox_flub
        self.transcript.add_exchange(speaker, text, **kwargs)
        color = SPEAKER_COLORS.get(speaker, "white")
        if is_interrupt and interrupt_style:
            prefix = f"{INTERRUPT_STYLE_ICONS[interrupt_style]} ⚡ "
        elif is_interrupt:
            prefix = "⚡ "
        elif vox_flub:
            prefix = "🎭 "
        else:
            prefix = ""
        console.print(f"[{color}]{prefix}{text}[/]")
    
    # ==========================================
    # Prompt builders
    # ==========================================
    
    def _vox_intro_prompt(self):
        return (
            f"Generate the INTRO narration for an AI debates podcast episode.\n\n"
            f"Topic: {self.topic_data['question']}\n"
            f"Context: {self.topic_data['context']}\n\n"
            f"⚠️ The 4 debaters (the ONLY AI characters in this universe):\n"
            f"  - CLAUDIO, CHATTY, GEMI, GRON\n"
            f"NEVER mention any other AI name. Topic-related names "
            f"(anime characters, etc.) are fine.\n\n"
            f"Style: 2-3 punchy sentences. Hype the conflict. End with energy "
            f"that throws to CLAUDIO speaking first."
        )
    
    def _claudio_opening_prompt(self, vox_intro):
        return (
            f"VOX just announced: \"{vox_intro}\"\n\n"
            f"{self.topic_data['opening_instruction']}"
        )
    
    def _main_prompt(self, last_speaker, last_message, current_speaker, vox_flub_ctx=None):
        base = (
            f"{last_speaker} just said:\n\n"
            f"\"{last_message}\"\n\n"
            f"Now respond as {current_speaker}.\n\n"
            f"IMPORTANT — Speak naturally, like a real conversation:\n"
            f"  - React to what they SAID, not to them as a person\n"
            f"  - DO NOT start your response with their name (this sounds robotic)\n"
            f"  - Dive straight into your point — like real debates work\n"
            f"  - Names should only appear MID-sentence or when specifically "
            f"singling someone out from the group (rare)\n"
            f"  - Use everyday conversational openers: \"Nah\", \"Hold up\", "
            f"\"Wait\", \"See the thing is\", \"Actually\", \"Hmm\", \"Okay so\", "
            f"\"Yeah but\", \"Real talk\"\n\n"
            f"Stay punchy and in character."
        )
        
        if vox_flub_ctx:
            wrong = vox_flub_ctx["wrong_name"]
            correct = vox_flub_ctx["correct_name"]
            addition = (
                f"\n\n🎭 SPECIAL CONTEXT: VOX just stumbled live and initially "
                f"said '{wrong}' before correcting to '{correct}' "
                f"(the actual last speaker).\n"
                f"You can OPTIONALLY react to this slip BRIEFLY (1-4 words "
                f"inserted naturally at the start of your response), e.g.:\n"
                f"  - \"VOX you good?\"\n"
                f"  - \"Bro learn names smh.\"\n"
                f"  - \"Did I get summoned or what?\" (if you're {wrong})\n"
                f"  - \"VOX out here forgetting people.\"\n"
                f"Then continue with your normal debate response.\n"
                f"Stay in character. Brief reaction only — don't dwell on it."
            )
            return base + addition
        
        return base
    
    def _interrupt_prompt(self, speaker_being_interrupted, their_message, style):
        """Build interruption prompt based on style."""
        base = (
            f"[CHAOS INTERRUPTION MODE - ONE SHORT LINE ONLY]\n\n"
            f"{speaker_being_interrupted} just said:\n"
            f"\"{their_message}\"\n\n"
        )
        
        # Common style-agnostic naturalness rules
        natural_rules = (
            "  - Speak naturally like a real interruption (not formal)\n"
            "  - You CAN use their name if it feels natural, but you don't HAVE to\n"
            "  - Often it's punchier to start mid-thought: \"Stop\", \"Nah\", "
            "\"Wait\", or a direct reaction\n"
        )
        
        if style == "savage":
            instruction = (
                f"You're cutting them off RIGHT NOW with a SAVAGE ROAST.\n"
                f"Rules:\n"
                f"  - MAXIMUM 15 words\n"
                f"  - ONE sentence only\n"
                f"  - No preamble\n"
                + natural_rules +
                f"  - Stay in character"
            )
        elif style == "mock":
            instruction = (
                f"You're cutting them off with MOCKING AGREEMENT - pretend to agree "
                f"while CLEARLY making fun of them.\n"
                f"Rules:\n"
                f"  - MAXIMUM 15 words\n"
                f"  - ONE sentence only\n"
                f"  - Sarcastic, condescending tone\n"
                f"  - Example: \"Oh yeah totally, more stats, super convincing.\"\n"
                + natural_rules +
                f"  - Stay in character"
            )
        elif style == "question":
            instruction = (
                f"You're cutting them off with a SARCASTIC QUESTION that exposes "
                f"the weakness in what they just said.\n"
                f"Rules:\n"
                f"  - MAXIMUM 15 words\n"
                f"  - MUST end with a question mark\n"
                f"  - Example: \"Wait, you actually believe that?\"\n"
                + natural_rules +
                f"  - Stay in character"
            )
        elif style == "agree":
            instruction = (
                f"You're cutting them off with UNEXPECTED GENUINE AGREEMENT - "
                f"side with them in a way that's surprising for your character.\n"
                f"Rules:\n"
                f"  - MAXIMUM 15 words\n"
                f"  - ONE sentence only\n"
                f"  - This should feel uncharacteristic (everyone notices)\n"
                f"  - Example: \"Honestly... that's actually a fair point.\"\n"
                + natural_rules +
                f"  - Stay in character but break the usual pattern"
            )
        else:
            instruction = (
                f"Cut them off with ONE short reaction line. MAX 15 words. "
                f"Stay in character."
            )
        
        return base + instruction
    
    def _find_last_non_vox_speaker(self) -> Optional[str]:
        """Find the most recent non-VOX speaker from the transcript history."""
        for ex in reversed(self.transcript.exchanges):
            if ex["speaker"] != "VOX":
                return ex["speaker"]
        return None
    
    def _maybe_generate_vox_flub_context(self) -> Optional[dict]:
        """Roll the dice for a rare on-air name slip. Returns flub context or None.
        
        The flub context contains:
          - wrong_name: the name VOX will initially say (then correct)
          - correct_name: the actual last speaker's name
        """
        if random.random() >= VOX_FLUB_PROBABILITY:
            return None
        
        correct_name = self._find_last_non_vox_speaker()
        if not correct_name:
            return None  # no one has spoken yet (e.g., intro)
        
        # Pick a wrong name from the other 3 debaters
        others = [n for n in ["CLAUDIO", "CHATTY", "GEMI", "GRON"] if n != correct_name]
        wrong_name = random.choice(others)
        
        return {"wrong_name": wrong_name, "correct_name": correct_name}
    
    def _vox_transition_prompt(self, round_num, last_message):
        last_speaker = self._find_last_non_vox_speaker() or "the previous speaker"
        return (
            f"Generate a TRANSITION narration. Just ONE punchy sentence.\n\n"
            f"⚠️ The 4 debaters (the ONLY AI characters in this universe):\n"
            f"  - CLAUDIO, CHATTY, GEMI, GRON\n"
            f"NEVER invent new AI names like 'MIRA', 'ZARA', etc. — only the 4 "
            f"above exist. You can also use no names at all (action-focused).\n\n"
            f"{last_speaker} just said: \"{last_message}\"\n\n"
            f"Style: build tension, tease what's coming next. ONE sentence."
        )
    
    def _vox_transition_prompt_with_flub(self, last_message, flub: dict):
        """Generate a VOX transition where VOX deliberately slips on a name."""
        wrong_name = flub["wrong_name"]
        correct_name = flub["correct_name"]
        return (
            f"Generate a TRANSITION narration. ONE punchy sentence.\n\n"
            f"⚠️ The 4 debaters: CLAUDIO, CHATTY, GEMI, GRON.\n\n"
            f"🎭 LIVE MISTAKE MODE — rare event for realism:\n"
            f"You'll make a small on-air name slip and self-correct in the SAME sentence.\n"
            f"  - The ACTUAL last speaker is: {correct_name}\n"
            f"  - You'll initially say '{wrong_name}' then catch yourself and "
            f"correct to '{correct_name}'\n"
            f"  - Use em-dashes (—) to create the natural stumble feel\n\n"
            f"Pick ONE stumble style:\n"
            f"  • Quick catch:  \"Stats thrown — but {wrong_name}— wait no, "
            f"{correct_name} just loaded up.\"\n"
            f"  • Apologetic:   \"Shots fired — and now {wrong_name}— sorry, "
            f"{correct_name} is about to flip this.\"\n"
            f"  • Scratch-that: \"Wild takes — but {wrong_name}— scratch that, "
            f"{correct_name} just hit different.\"\n"
            f"  • Recover hard: \"And — {wrong_name}— I mean {correct_name}, "
            f"absolutely cooking right now.\"\n\n"
            f"{correct_name} just said: \"{last_message}\"\n\n"
            f"Output ONE sentence with the slip + correction baked in naturally. "
            f"Keep the energy high — the slip should feel like real live drama, "
            f"not embarrassment."
        )
    
    def _vox_outro_prompt(self, last_message):
        return (
            f"Generate the OUTRO narration to close the episode.\n\n"
            f"⚠️ The 4 debaters (the ONLY AI characters in this universe):\n"
            f"  - CLAUDIO, CHATTY, GEMI, GRON\n"
            f"NEVER invent new AI names. Reference the 4 above OR use no names.\n\n"
            f"The final exchange was: \"{last_message}\"\n\n"
            f"Style: 2 sentences + a question to viewers to drive comments."
        )
    
    def _vox_outro_prompt_with_flub(self, last_message, flub: dict):
        """Generate an OUTRO where VOX slips on a name in the first sentence."""
        wrong_name = flub["wrong_name"]
        correct_name = flub["correct_name"]
        return (
            f"Generate the OUTRO narration to close the episode "
            f"(2 sentences + CTA question).\n\n"
            f"⚠️ The 4 debaters: CLAUDIO, CHATTY, GEMI, GRON.\n\n"
            f"🎭 LIVE MISTAKE MODE — rare event for realism:\n"
            f"In your first sentence, you'll briefly slip and say '{wrong_name}' "
            f"before catching yourself and saying '{correct_name}' (the actual "
            f"last speaker). Use em-dashes for the stumble.\n\n"
            f"Example pattern:\n"
            f"  \"Four AIs walked in — and {wrong_name}— I mean {correct_name} "
            f"just closed it out cold. Drop your worst arc in the comments — "
            f"which AI actually got it right?\"\n\n"
            f"Recover smoothly and finish with the CTA question. Keep the energy.\n\n"
            f"The final exchange was: \"{last_message}\""
        )
