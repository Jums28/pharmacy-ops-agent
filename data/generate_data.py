"""Generate synthetic data for a single pharmacy store.

No real customer or company data is used. Run:
    python data/generate_data.py
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
OUT = Path(__file__).parent
TODAY = date(2026, 12, 11)

PRODUCTS = [
    # sku, name, category, unit_price, avg_daily_sales, supplier
    ("SKU001", "Dipirona 500mg 10cp", "Analgésicos", 6.90, 14, "DistriFarma"),
    ("SKU002", "Paracetamol 750mg 20cp", "Analgésicos", 9.50, 11, "DistriFarma"),
    ("SKU003", "Ibuprofeno 400mg 10cp", "Analgésicos", 12.40, 7, "DistriFarma"),
    ("SKU004", "Loratadina 10mg 12cp", "Antialérgicos", 15.90, 4, "MedSupply"),
    ("SKU005", "Omeprazol 20mg 28cp", "Gastro", 18.70, 6, "MedSupply"),
    ("SKU006", "Soro Fisiológico 500ml", "Higiene", 7.80, 9, "Amazon Saúde"),
    ("SKU007", "Protetor Solar FPS50", "Dermocosméticos", 59.90, 3, "Amazon Saúde"),
    ("SKU008", "Repelente Spray 100ml", "Higiene", 24.90, 8, "Amazon Saúde"),
    ("SKU009", "Vitamina C 1g 10cp eferv.", "Vitaminas", 16.50, 5, "MedSupply"),
    ("SKU010", "Losartana 50mg 30cp", "Contínuo", 11.20, 10, "DistriFarma"),
    ("SKU011", "Metformina 850mg 30cp", "Contínuo", 9.90, 9, "DistriFarma"),
    ("SKU012", "Fralda Infantil G 30un", "Infantil", 54.90, 2, "Amazon Saúde"),
    ("SKU013", "Termômetro Digital", "Equipamentos", 29.90, 1, "MedSupply"),
    ("SKU014", "Álcool em Gel 70% 500ml", "Higiene", 13.90, 6, "Amazon Saúde"),
    ("SKU015", "Amoxicilina 500mg 21cp", "Antibióticos (receita)", 27.50, 3, "DistriFarma"),
]

LEAD_TIME_DAYS = {"DistriFarma": 2, "MedSupply": 4, "Amazon Saúde": 6}


def main() -> None:
    # 60 days of sales history
    days = [TODAY - timedelta(days=i) for i in range(60, 0, -1)]
    rows = []
    for sku, name, cat, price, avg, _ in PRODUCTS:
        for d in days:
            seasonal = 1.4 if (cat == "Higiene" and d.month == 12) else 1.0
            weekend = 0.8 if d.weekday() == 6 else 1.0
            qty = RNG.poisson(avg * seasonal * weekend)
            rows.append({"date": d.isoformat(), "sku": sku, "qty": int(qty),
                         "revenue": round(qty * price, 2)})
    pd.DataFrame(rows).to_csv(OUT / "sales.csv", index=False)

    # Current stock snapshot, with a few deliberate problems to find
    stock_rows = []
    for sku, name, cat, price, avg, supplier in PRODUCTS:
        days_cover = RNG.integers(2, 25)
        stock = int(avg * days_cover)
        expiry = TODAY + timedelta(days=int(RNG.integers(40, 400)))
        stock_rows.append({"sku": sku, "name": name, "category": cat,
                           "unit_price": price, "stock": stock, "expiry_date": expiry.isoformat(),
                           "supplier": supplier, "lead_time_days": LEAD_TIME_DAYS[supplier]})
    stock = pd.DataFrame(stock_rows)
    stock.loc[stock.sku == "SKU001", "stock"] = 9          # best seller almost out
    stock.loc[stock.sku == "SKU010", "stock"] = 15         # continuous-use drug, low
    stock.loc[stock.sku == "SKU007", "expiry_date"] = (TODAY + timedelta(days=20)).isoformat()
    stock.loc[stock.sku == "SKU013", "stock"] = 48         # overstock, slow mover
    stock.to_csv(OUT / "products.csv", index=False)
    print(f"Wrote {len(rows)} sales rows and {len(stock)} products to {OUT}")


if __name__ == "__main__":
    main()
