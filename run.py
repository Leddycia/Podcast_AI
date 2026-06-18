"""
Entry point: generate a podcast episode.

Usage:
    python run.py                              # Default episode, random ordering
    python run.py --topic marvel-vs-dc         # Specific topic
    python run.py --rounds 4                   # More rounds
    python run.py --seed 42                    # Reproducible run (for testing)
    python run.py --list-topics                # List available topics
"""

import argparse
import sys

from dotenv import load_dotenv
load_dotenv()  # Load API keys from .env BEFORE importing agents

from orchestrator import EpisodeOrchestrator
from config import EPISODE_TOPICS


def list_topics():
    print("\n📚 Available topics:\n")
    for tid, tdata in EPISODE_TOPICS.items():
        print(f"  {tid:30s} → {tdata['question']}")
    print()


def check_env() -> bool:
    import os
    required = ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "XAI_API_KEY"]
    missing = []
    for key in required:
        value = os.getenv(key)
        if not value or "REPLACE_ME" in value:
            missing.append(key)
    
    if missing:
        print("\n❌ Missing or unconfigured API keys:")
        for k in missing:
            print(f"   • {k}")
        print("\n👉 Copy .env.example to .env and fill in your real keys.\n")
        return False
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Generate an AI Debates podcast episode."
    )
    parser.add_argument(
        "--topic", type=str, default="big-three-worst-arcs",
        help="Topic ID from config.EPISODE_TOPICS"
    )
    parser.add_argument(
        "--rounds", type=int, default=None,
        help="Number of debate rounds (default: 3)"
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Random seed for reproducible director decisions (optional)"
    )
    parser.add_argument(
        "--list-topics", action="store_true",
        help="List all available topic IDs and exit"
    )
    
    args = parser.parse_args()
    
    if args.list_topics:
        list_topics()
        return
    
    if not check_env():
        sys.exit(1)
    
    if args.topic not in EPISODE_TOPICS:
        print(f"\n❌ Topic '{args.topic}' not found.")
        list_topics()
        sys.exit(1)
    
    orchestrator = EpisodeOrchestrator(
        topic_id=args.topic,
        rounds=args.rounds,
        seed=args.seed,
    )
    orchestrator.run()


if __name__ == "__main__":
    main()
