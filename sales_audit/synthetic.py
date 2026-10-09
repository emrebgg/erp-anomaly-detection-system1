from pathlib import Path
import numpy as np
import pandas as pd

SCENARIOS = ["vat_mismatch", "total_mismatch", "discount_without_approval",
             "missing_shipment", "price_outlier", "duplicate_invoice"]


def generate_partition(name: str, n: int, seed: int, start: str):
    """Independent time windows. Labels never enter detector inputs."""
    rng = np.random.default_rng(seed)
    rows, events, labels = [], [], []
    for i in range(n):
        case = f"{name}-{i:05d}"
        scenario = SCENARIOS[i % len(SCENARIOS)] if rng.random() < .08 else "normal"
        product = int(rng.integers(0, 12))
        reference = round(80 * 1.32 ** product, 2)
        price = round(reference * rng.lognormal(0, .10), 2)
        qty = int(rng.integers(1, 60))
        discount = float(rng.choice([0, .03, .05, .10, .15, .25]))
        approved = True  # approved normal high discounts are valid
        physical = bool(rng.random() > .15)
        prebilling = bool(rng.random() < .08)
        cancelled = bool(rng.random() < .04) and scenario == "normal"
        issued = not cancelled
        if scenario == "price_outlier":
            price = round(reference * rng.uniform(1.6, 3.3), 2)
        elif scenario == "discount_without_approval":
            discount, approved = float(rng.uniform(.18, .38)), False
        if scenario == "missing_shipment":
            physical, prebilling, cancelled, issued = True, False, False, True
        net = round(qty * price * (1 - discount), 2)
        # Demonstration rates only: not a product/date-specific legal rate table.
        rate = float(rng.choice([.10, .20]))
        vat = round(net * rate, 2)
        total = round(net + vat, 2)
        if scenario == "vat_mismatch":
            vat = round(vat + max(.25, vat * rng.uniform(.01, .25)), 2)
            total = round(net + vat, 2)
        if scenario == "total_mismatch":
            total = round(total + max(.25, total * rng.uniform(.005, .10)), 2)
        invoice = f"{name.upper()}2026{i:08d}" if issued else ""
        row = dict(case_id=case, company_id="DEMO-A", customer_id=f"C{int(rng.integers(1, 100)):03d}",
                   product_id=f"P{product:02d}", invoice_number=invoice, fiscal_year=2026,
                   quantity=qty, unit_price=price, reference_price=reference,
                   discount_rate=round(discount, 4), discount_approved=approved,
                   net_amount=net, vat_rate=rate, vat_amount=vat, total_amount=total,
                   shipment_required=physical, prebilling_allowed=prebilling,
                   case_closed=True, currency="TRY")
        stamp = pd.Timestamp(start, tz="Europe/Istanbul") + pd.Timedelta(minutes=i * 40)
        activities = [("order_created", stamp)]
        if cancelled:
            activities.append(("order_cancelled", stamp + pd.Timedelta(hours=2)))
        else:
            if physical and scenario != "missing_shipment":
                activities.append(("shipment_recorded", stamp + pd.Timedelta(days=int(rng.integers(1, 5)))))
            if issued:
                invoice_time = stamp + pd.Timedelta(hours=3) if prebilling else stamp + pd.Timedelta(days=5)
                activities.append(("invoice_issued", invoice_time))
            # Part payments are normal and have distinct event IDs.
            for j in range(1 if rng.random() < .8 else 2):
                activities.append(("payment_recorded", stamp + pd.Timedelta(days=8 + j * 3)))
        activities.append(("case_closed", stamp + pd.Timedelta(days=15)))
        for j, (activity, timestamp) in enumerate(sorted(activities, key=lambda p: p[1])):
            events.append(dict(event_id=f"{case}-E{j}", case_id=case, activity=activity,
                               timestamp=timestamp.isoformat(), actor_id=f"U{int(rng.integers(1, 15)):02d}"))
        rows.append(row)
        labels.append(dict(case_id=case, is_anomaly=int(scenario != "normal"), scenario=scenario))
        if scenario == "duplicate_invoice":
            # Create a separate business document; both members of the pair are labelled.
            candidates = [k for k in range(i) if labels[k]["scenario"] == "normal" and rows[k]["invoice_number"]]
            if candidates:
                k = candidates[-1]
                row["invoice_number"] = rows[k]["invoice_number"]
                labels[k].update(is_anomaly=1, scenario="duplicate_invoice")
            else:
                labels[-1].update(is_anomaly=0, scenario="normal")
    return pd.DataFrame(rows), pd.DataFrame(events), pd.DataFrame(labels)


def generate_demo(directory: Path, seed=42):
    directory.mkdir(parents=True, exist_ok=True)
    specs = [("train", 1800, "2026-01-01"), ("validation", 600, "2026-04-01"),
             ("test", 900, "2026-07-01")]
    for k, (name, n, start) in enumerate(specs):
        for kind, frame in zip(["transactions", "events", "labels"], generate_partition(name, n, seed + k, start)):
            frame.to_csv(directory / f"{name}_{kind}.csv", index=False, encoding="utf-8")
