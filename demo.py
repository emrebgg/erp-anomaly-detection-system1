import argparse
import json
from pathlib import Path
from sales_audit.synthetic import generate_demo
from sales_audit.detector import run_benchmark


def main():
    parser = argparse.ArgumentParser(description="Satış loglarında System 1 anomali prototipi")
    parser.add_argument("--laya", action="store_true", help="Yerel Laya çok dilli karşılaştırmasını da çalıştır")
    parser.add_argument("--laya-limit", type=int, default=200)
    parser.add_argument("--laya-device", choices=["cpu", "cuda"])
    parser.add_argument("--only-laya", action="store_true", help="Mevcut demo çıktısına Laya deneyi ekle")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    data, output = root / "data" / "demo", root / "outputs"
    if not args.only_laya:
        generate_demo(data)
        report, _, _ = run_benchmark(data, output)
        print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))
    if args.laya or args.only_laya:
        if args.laya_limit < 1:
            parser.error("--laya-limit pozitif olmalı")
        from sales_audit.laya_adapter import run_laya
        report = run_laya(data, output, args.laya_limit, args.laya_device)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    from sales_audit.report import write_report
    write_report(output)
    print(f"İnceleme raporu: {output / 'report.html'}")


if __name__ == "__main__":
    main()
