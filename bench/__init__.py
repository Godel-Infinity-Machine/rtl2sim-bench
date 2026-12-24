"""RTL2Sim-Bench reproducibility tools."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "tasks" / "ibex-fetch-fifo"
PUBLIC = TASK / "environment" / "public.jsonl"
HOLDOUT = TASK / "tests" / "heldout.jsonl"
RTL = TASK / "environment" / "ibex" / "ibex_fetch_fifo.sv"
