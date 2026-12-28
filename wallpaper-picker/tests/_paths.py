"""Locate this configuration's backend without relying on the working directory."""
import sys
from pathlib import Path

CONFIG_ROOT = Path(__file__).resolve().parents[1]
BACKEND = CONFIG_ROOT / "backend"
sys.path.insert(0, str(BACKEND))
