"""Use the standalone Skill source in a checkout; wheels include the same file."""

from pathlib import Path

if not Path(__file__).with_name("escalation_engine.py").exists():
    __path__.append(
        str(Path(__file__).resolve().parents[4] / "ecosystem_assets/confirm-then-escalate-skill/scripts")
    )
