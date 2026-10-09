import argparse
from pathlib import Path
from procurement.pipeline import run, export_reports


def main():
    parser = argparse.ArgumentParser(description="BPI Challenge 2019 gerçek satın alma loglarında System 1")
    parser.add_argument("--refresh", action="store_true", help="XES normalizasyonunu yeniden yap")
    parser.add_argument("--laya", action="store_true", help="BPI kontrollü deneyine yerel Laya karşılaştırmasını ekle")
    parser.add_argument("--only-laya", action="store_true")
    parser.add_argument("--laya-limit", type=int, default=200)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if not args.only_laya:
        run(root, args.refresh)
    if args.laya or args.only_laya:
        if args.laya_limit < 1:
            parser.error("--laya-limit pozitif olmalı")
        from procurement.benchmark import laya_benchmark
        laya_benchmark(root / "outputs" / "bpi2019", args.laya_limit)
    export_reports(root / "outputs" / "bpi2019")
    print("BPI 2019 prototipi hazır: outputs/bpi2019/report.html", flush=True)


if __name__ == "__main__":
    main()
