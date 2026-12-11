"""Business tools the agent can call.

Every tool is plain pandas: deterministic, testable, and the single source of
truth for numbers. The LLM decides *which* tool to call and explains results,
but never invents figures.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
TODAY = date(2026, 12, 11)  # fixed "today" so results are reproducible
SAFETY_DAYS = 3             # extra days of cover on top of supplier lead time
TARGET_COVER_DAYS = 14      # how many days of stock a restock should cover


def _load() -> tuple[pd.DataFrame, pd.DataFrame]:
    products = pd.read_csv(DATA_DIR / "products.csv")
    sales = pd.read_csv(DATA_DIR / "sales.csv", parse_dates=["date"])
    return products, sales


def _avg_daily_sales(sales: pd.DataFrame, days: int = 28) -> pd.Series:
    cutoff = pd.Timestamp(TODAY) - pd.Timedelta(days=days)
    recent = sales[sales["date"] >= cutoff]
    return recent.groupby("sku")["qty"].sum() / days


def stock_status() -> list[dict]:
    """Days of stock cover per product and whether it needs restocking."""
    products, sales = _load()
    avg = _avg_daily_sales(sales)
    df = products.copy()
    df["avg_daily_sales"] = df["sku"].map(avg).fillna(0).round(1)
    df["days_of_cover"] = (df["stock"] / df["avg_daily_sales"].replace(0, pd.NA)).round(1)
    df["reorder_point_days"] = df["lead_time_days"] + SAFETY_DAYS
    df["needs_restock"] = df["days_of_cover"] <= df["reorder_point_days"]
    df["overstock"] = df["days_of_cover"] > 45
    cols = ["sku", "name", "stock", "avg_daily_sales", "days_of_cover",
            "lead_time_days", "needs_restock", "overstock", "supplier"]
    return df[cols].sort_values("days_of_cover").to_dict(orient="records")


def suggest_restock() -> list[dict]:
    """Suggested order quantity for each product that needs restocking."""
    out = []
    for item in stock_status():
        if not item["needs_restock"]:
            continue
        target = item["avg_daily_sales"] * (TARGET_COVER_DAYS + item["lead_time_days"])
        qty = max(0, round(target - item["stock"]))
        out.append({"sku": item["sku"], "name": item["name"], "supplier": item["supplier"],
                    "current_stock": item["stock"], "days_of_cover": item["days_of_cover"],
                    "suggested_qty": qty})
    return out


def expiring_products(within_days: int = 60) -> list[dict]:
    """Products whose expiry date is within the given number of days."""
    products, _ = _load()
    products["expiry_date"] = pd.to_datetime(products["expiry_date"]).dt.date
    products["days_to_expiry"] = products["expiry_date"].map(lambda d: (d - TODAY).days)
    soon = products[products["days_to_expiry"] <= within_days]
    return soon[["sku", "name", "stock", "expiry_date", "days_to_expiry"]] \
        .astype({"expiry_date": str}).to_dict(orient="records")


def sales_summary(days: int = 7) -> dict:
    """Revenue and units for the last N days vs. the N days before."""
    products, sales = _load()
    end = pd.Timestamp(TODAY)
    cur = sales[(sales["date"] >= end - pd.Timedelta(days=days)) & (sales["date"] < end)]
    prev = sales[(sales["date"] >= end - pd.Timedelta(days=2 * days)) &
                 (sales["date"] < end - pd.Timedelta(days=days))]
    top = (cur.groupby("sku")["revenue"].sum().sort_values(ascending=False).head(5)
           .rename(index=dict(zip(products.sku, products.name))).round(2))
    rev, prev_rev = round(cur["revenue"].sum(), 2), round(prev["revenue"].sum(), 2)
    change = round((rev - prev_rev) / prev_rev * 100, 1) if prev_rev else None
    return {"period_days": days, "revenue": rev, "previous_revenue": prev_rev,
            "change_pct": change, "units": int(cur["qty"].sum()),
            "top_products_by_revenue": top.to_dict()}


def create_purchase_order(items: list[dict], approved_by: str) -> dict:
    """Save a purchase order draft. Only called AFTER a human approves it."""
    REPORTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = REPORTS_DIR / f"purchase_order_{stamp}.csv"
    df = pd.DataFrame(items)
    df["approved_by"] = approved_by
    df.to_csv(path, index=False)
    return {"saved_to": str(path.relative_to(REPORTS_DIR.parent)), "lines": len(df)}


# JSON schemas the model sees (Claude tool use format)
TOOL_SCHEMAS = [
    {"name": "stock_status",
     "description": "Days of stock cover for every product, flags for restock and overstock.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "suggest_restock",
     "description": "Suggested order quantities for products below their reorder point.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "expiring_products",
     "description": "Products expiring within N days.",
     "input_schema": {"type": "object", "properties": {
         "within_days": {"type": "integer", "description": "Window in days, default 60"}}}},
    {"name": "sales_summary",
     "description": "Revenue, units and top products for the last N days vs. the previous N days.",
     "input_schema": {"type": "object", "properties": {
         "days": {"type": "integer", "description": "Period length in days, default 7"}}}},
    {"name": "create_purchase_order",
     "description": ("Save a purchase order. Requires human approval: the program asks the "
                     "store manager before this runs. Each item needs sku, name, supplier, qty."),
     "input_schema": {"type": "object", "properties": {
         "items": {"type": "array", "items": {"type": "object", "properties": {
             "sku": {"type": "string"}, "name": {"type": "string"},
             "supplier": {"type": "string"}, "qty": {"type": "integer"}},
             "required": ["sku", "name", "supplier", "qty"]}}},
         "required": ["items"]}},
]

TOOLS = {"stock_status": stock_status, "suggest_restock": suggest_restock,
         "expiring_products": expiring_products, "sales_summary": sales_summary}
