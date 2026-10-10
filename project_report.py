"""Create the measured accounting prototype handoff without fitting models."""
from pathlib import Path
from ledger_benchmark.handoff import build

if __name__ == "__main__":
    build(Path(__file__).resolve().parent)
