"""Streamlit entry point for the reviewable launch-brief workspace."""
from pathlib import Path
import sys

SRC = Path(__file__).resolve().parents[1]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from app.workspace_ui import parse_paths, render

if __name__ == "__main__":
    render(*parse_paths())
