"""Native Streamlit page beside the original five-tab Beagle workbench."""
from pathlib import Path
import sys

src=Path(__file__).resolve().parents[2]
if str(src) not in sys.path:sys.path.insert(0,str(src))

from app.retrieval_workbench import main

main()
