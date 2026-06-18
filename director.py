"""
Director v3: dynamic speaker ordering + RANDOMIZED interruptions.

KEY IMPROVEMENTS vs v2:
  1. Episode-wide chaos modifier (each episode has a different "feel")
  2. Stacked interruptions (15% chance of double interruption)
  3. Random interruption STYLES (savage / mock / question / agree)
  4. Reduced GRON interrupter bonus (more balanced selection)

Selection logic for main speakers:
  1. CALLOUTS: name mentioned → 8x priority
  2. RECENCY: not in last 3 turns → 1.5x bonus
  3. NO REPEAT: last speaker → 0.1x penalty (unless called out)
  4. BALANCE: underdog (lowest speak count) → 1.8x boost
  5. CHAOS: GRON → 1.3x

Interruption logic:
  - Base rates per round: 20% / 40% / 60%
  - Applied chaos modifier (0.8 to 1.2 per episode): real rate = base * modifier
  - On interrupt: pick style + pick interrupter
  - 15% chance of a second stacked interruption (different interrupter)
"""

import random
import re
from typing import List, Optional


class DebateDirector:
    """Picks next speakers, decides interruptions, with episode-wide randomness."""
    
    # === Main speaker selection weights ===
    CALLOUT_WEIGHT = 8.0
    RECENCY_BONUS = 1.5
    NO_REPEAT_PENALTY = 0.1
    UNDERDOG_BOOST = 1.8
    GRON_CHAOS_BONUS = 1.3
    
    # === Interruption base rates per round ===
    INTERRUPT_RATES = {
        1: 0.20,
        2: 0.40,
        3: 0.60,
    }
    DEFAULT_INTERRUPT_RATE = 0.60
    INTERRUPT_RATE_CAP = 0.90   # never exceed 90% (still need main exchanges)
    
    # === Episode-wide chaos modifier ===
    # Each episode rolls a multiplier in this range, applied to all interrupt rates
    CHAOS_MOD_MIN = 0.8
    CHAOS_MOD_MAX = 1.2
    
    # === Stacked interruption ===
    # After an interruption, chance a SECOND one follows
    STACKED_INTERRUPT_PROB = 0.15
    
    # === Interrupter weights ===
    # GRON used to be 3x; reduced to 1.8x for more variety
    GRON_INTERRUPT_BONUS = 1.8
    
    # === Interruption type weights ===
    INTERRUPT_TYPE_WEIGHTS = {
        "savage":   0.55,   # cut them off with a roast
        "mock":     0.20,   # mocking agreement, sarcastic
        "question": 0.15,   # sarcastic question exposing their argument
        "agree":    0.10,   # unexpected genuine agreement
    }
    
    def __init__(self, all_speakers: List[str], seed: Optional[int] = None):
        self.all_speakers = all_speakers
        if seed is not None:
            random.seed(seed)
        
        # Roll this episode's chaos modifier (stays fixed for the whole episode)
        self.chaos_mod = random.uniform(self.CHAOS_MOD_MIN, self.CHAOS_MOD_MAX)
    
    # ==========================================
    # Episode-wide info
    # ==========================================
    
    def chaos_label(self) -> str:
        """Human-readable label for the chaos modifier."""
        m = self.chaos_mod
        if m < 0.85:    return "very calm"
        if m < 0.95:    return "relatively calm"
        if m < 1.05:    return "balanced"
        if m < 1.15:    return "heated"
        return "very chaotic"
    
    def effective_interrupt_rate(self, round_num: int) -> float:
        """Get the actual interrupt rate for a round, with chaos modifier applied."""
        base = self.INTERRUPT_RATES.get(round_num, self.DEFAULT_INTERRUPT_RATE)
        return min(base * self.chaos_mod, self.INTERRUPT_RATE_CAP)
    
    # ==========================================
    # Main speaker selection
    # ==========================================
    
    def choose_next_speaker(
        self,
        last_message: str,
        last_speaker: str,
        speaker_history: List[str],
        speak_counts: dict,
    ) -> str:
        weights = {name: 1.0 for name in self.all_speakers}
        
        # 1. Callouts (excluding self-mentions by the last speaker)
        callouts = [c for c in self._detect_callouts(last_message) if c != last_speaker]
        for name in callouts:
            if name in weights:
                weights[name] *= self.CALLOUT_WEIGHT
        
        # 2. Recency bonus
        recent_3 = speaker_history[-3:] if len(speaker_history) >= 3 else speaker_history
        for name in self.all_speakers:
            if name not in recent_3:
                weights[name] *= self.RECENCY_BONUS
        
        # 3. No-repeat penalty
        if last_speaker in weights and last_speaker not in callouts:
            weights[last_speaker] *= self.NO_REPEAT_PENALTY
        
        # 4. Underdog boost
        if speak_counts:
            max_c = max(speak_counts.values())
            min_c = min(speak_counts.values())
            if max_c - min_c > 1:
                for name in self.all_speakers:
                    if speak_counts.get(name, 0) == min_c:
                        weights[name] *= self.UNDERDOG_BOOST
        
        # 5. GRON chaos
        if "GRON" in weights:
            weights["GRON"] *= self.GRON_CHAOS_BONUS
        
        speakers = list(weights.keys())
        probs = list(weights.values())
        return random.choices(speakers, weights=probs)[0]
    
    # ==========================================
    # Interruption logic
    # ==========================================
    
    def should_interrupt(self, round_num: int) -> bool:
        """Decide if an interruption fires (uses chaos-modified rate)."""
        return random.random() < self.effective_interrupt_rate(round_num)
    
    def should_stack_interrupt(self) -> bool:
        """Decide if a second interruption stacks on the first."""
        return random.random() < self.STACKED_INTERRUPT_PROB
    
    def choose_interrupter(
        self,
        last_speaker: str,
        exclude: Optional[List[str]] = None,
    ) -> Optional[str]:
        """Pick who interrupts. GRON has 1.8x weight (reduced from 3x)."""
        excluded = {last_speaker}
        if exclude:
            excluded.update(exclude)
        
        candidates = [s for s in self.all_speakers if s not in excluded]
        if not candidates:
            return None
        
        weights = [
            self.GRON_INTERRUPT_BONUS if c == "GRON" else 1.0
            for c in candidates
        ]
        return random.choices(candidates, weights=weights)[0]
    
    def choose_interrupt_type(self) -> str:
        """Pick the style of interruption: savage / mock / question / agree."""
        types = list(self.INTERRUPT_TYPE_WEIGHTS.keys())
        weights = list(self.INTERRUPT_TYPE_WEIGHTS.values())
        return random.choices(types, weights=weights)[0]
    
    # ==========================================
    # Helpers
    # ==========================================
    
    def _detect_callouts(self, message: str) -> List[str]:
        """Detect if any speaker's name appears in the message (whole word)."""
        callouts = []
        msg_upper = message.upper()
        for name in self.all_speakers:
            pattern = r'\b' + re.escape(name.upper()) + r'\b'
            if re.search(pattern, msg_upper):
                callouts.append(name)
        return callouts
