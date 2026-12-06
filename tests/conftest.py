"""Tests run from the repository root (paths like configs/ and labels/ are relative to it) and need no
model, no GPU and no data/ folder: they check the rules, metrics and promises of the code."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "scilit" / "src"))
