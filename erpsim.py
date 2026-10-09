from pathlib import Path
from erp_benchmark.pipeline import run

if __name__ == '__main__':
    run(Path(__file__).resolve().parent)
