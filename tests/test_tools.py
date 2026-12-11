from agent.tools import expiring_products, sales_summary, stock_status, suggest_restock


def test_best_seller_low_stock_is_flagged():
    skus = {r["sku"] for r in suggest_restock()}
    assert "SKU001" in skus  # Dipirona was set almost out of stock


def test_suggested_quantities_are_positive():
    assert all(r["suggested_qty"] > 0 for r in suggest_restock())


def test_sunscreen_expiring_soon():
    assert "SKU007" in {e["sku"] for e in expiring_products(30)}


def test_thermometer_is_overstock():
    item = next(s for s in stock_status() if s["sku"] == "SKU013")
    assert item["overstock"]


def test_sales_summary_has_revenue():
    s = sales_summary(7)
    assert s["revenue"] > 0 and len(s["top_products_by_revenue"]) == 5
