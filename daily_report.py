"""Daily store briefing: the automation half of the project.

Runs every morning (cron, Task Scheduler or n8n) and writes a Markdown report.
Works without an API key; with ANTHROPIC_API_KEY set, Claude adds a short
plain-language summary on top of the numbers.

    python daily_report.py            # numbers only
    python daily_report.py --ai       # numbers + Claude summary
"""
from __future__ import annotations

import argparse
import json
import os

from dotenv import load_dotenv

from agent.tools import (REPORTS_DIR, TODAY, expiring_products, sales_summary,
                         stock_status, suggest_restock)


def build_report() -> tuple[str, dict]:
    sales = sales_summary(7)
    restock = suggest_restock()
    expiring = expiring_products(60)
    overstock = [s for s in stock_status() if s["overstock"]]
    facts = {"sales": sales, "restock": restock, "expiring": expiring, "overstock": overstock}

    brl = lambda v: f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    lines = [f"# Relatório da loja – {TODAY.strftime('%d/%m/%Y')}", "",
             "## Vendas (últimos 7 dias)",
             f"- Faturamento: **{brl(sales['revenue'])}** "
             f"({sales['change_pct']:+.1f}% vs. 7 dias anteriores)",
             f"- Unidades vendidas: {sales['units']}", "",
             "## Repor hoje"]
    lines += [f"- **{r['name']}**: estoque {r['current_stock']} "
              f"({r['days_of_cover']} dias) → pedir **{r['suggested_qty']}** ({r['supplier']})"
              for r in restock] or ["- Nada a repor."]
    lines += ["", "## Vencendo em até 60 dias"]
    lines += [f"- {e['name']}: {e['stock']} un., vence em {e['days_to_expiry']} dias"
              for e in expiring] or ["- Nenhum."]
    lines += ["", "## Estoque parado (mais de 45 dias de cobertura)"]
    lines += [f"- {o['name']}: {o['stock']} un. ({o['days_of_cover']} dias)"
              for o in overstock] or ["- Nenhum."]
    return "\n".join(lines) + "\n", facts


def ai_summary(facts: dict) -> str:
    from anthropic import Anthropic
    client = Anthropic()
    resp = client.messages.create(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=400,
        system=("You write a 3-bullet morning briefing in Brazilian Portuguese for a pharmacy "
                "manager. Use only the numbers given. Put the most urgent action first."),
        messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False, default=str)}])
    return resp.content[0].text


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true", help="add a Claude-written summary")
    args = parser.parse_args()

    report, facts = build_report()
    if args.ai:
        report = report.replace("\n\n", "\n\n## Resumo (IA)\n" + ai_summary(facts) + "\n\n", 1)
    REPORTS_DIR.mkdir(exist_ok=True)
    path = REPORTS_DIR / f"relatorio_{TODAY.isoformat()}.md"
    path.write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()
