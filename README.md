# Pharmacy Ops Agent 💊🤖

An AI agent built with **Claude (tool use)** that helps a pharmacy store manager decide **what to restock, what is about to expire and how sales are going**, plus a daily automated briefing.

I built it from a workflow I ran myself for three years as a **store supervisor in pharmacy retail**: every morning, someone checks shelves and spreadsheets by hand to decide what to order. This project maps that process, decides where AI actually helps, and keeps a human in charge of the decisions that cost money.

> All data is synthetic (`data/generate_data.py`). No real company or customer data is used.

---

## 1. The business problem

| | |
|---|---|
| **Who** | Manager of a single pharmacy store |
| **Pain** | Restock decisions are made by eye. Best sellers run out (lost sales), slow items pile up (cash tied up), products expire on the shelf (write-offs). |
| **Goal** | In under 2 minutes each morning, know what needs action today, with numbers the manager can trust. |
| **Success metrics** | Fewer stock-outs of top-20 products · lower expiry write-offs · time spent on the morning check |

## 2. Process map: current state → where AI fits

```
Current state (manual)                         With the agent
─────────────────────────                      ──────────────────────────────────────
1. Walk the shelves / open stock sheet   →     daily_report.py runs automatically
2. Guess which items are running low     →     tool: stock_status (days of cover, rule-based)
3. Decide quantity to order              →     tool: suggest_restock (avg sales × lead time)
4. Check expiry dates (often forgotten)  →     tool: expiring_products
5. Write the order and send to supplier  →     agent drafts it → MANAGER APPROVES → saved
6. Ad-hoc questions ("how was the week?")→     chat with the agent in plain Portuguese
```

**Design decisions (why not "AI for everything"):**

- **Calculations are plain code, not the LLM.** Days of cover, reorder point and order quantity are deterministic pandas functions. The model chooses which tool to call and explains the result; it is instructed to never state a number that did not come from a tool.
- **The morning report does not need AI at all.** It is a simple automation. Claude only adds an optional 3-bullet summary (`--ai`).
- **Human in the loop for money.** The agent can *propose* a purchase order, but `create_purchase_order` only runs after the manager types their name to approve it.
- **Guardrails:** prescription-only items are flagged for pharmacist sign-off, and out-of-scope questions are declined.

## 3. How it works

```
Manager ──question──▶ Claude (system prompt + tool schemas)
                          │  tool_use
                          ▼
              agent/tools.py  (pandas on CSV data)
                          │  tool_result (JSON)
                          ▼
                     Claude explains ──▶ Manager
                          │
            create_purchase_order? ──▶ approval prompt ──▶ reports/purchase_order_*.csv
```

| File | What it does |
|---|---|
| `agent/tools.py` | Business logic + tool schemas: `stock_status`, `suggest_restock`, `expiring_products`, `sales_summary`, `create_purchase_order` |
| `agent/agent.py` | Claude tool-use loop with the approval gate |
| `daily_report.py` | Morning briefing in Markdown (works without an API key) |
| `data/generate_data.py` | Synthetic data: 15 products, 60 days of sales, with deliberate problems to find |
| `tests/test_tools.py` | Checks that the tools catch the planted problems |

## 4. Example output

Daily report (`python daily_report.py`), see [docs/exemplo_relatorio.md](docs/exemplo_relatorio.md):

```
## Repor hoje
- Dipirona 500mg 10cp: estoque 9 (0.7 dias) → pedir 210 (DistriFarma)
- Losartana 50mg 30cp: estoque 15 (1.7 dias) → pedir 127 (DistriFarma)
- Ibuprofeno 400mg 10cp: estoque 28 (4.6 dias) → pedir 70 (DistriFarma)

## Vencendo em até 60 dias
- Protetor Solar FPS50: 66 un., vence em 20 dias
```

Chat with the agent (`python -m agent.agent`):

```
Gerente> O que preciso repor hoje?
  [tool] suggest_restock({})
Agente> ...
```

## 5. Run it

```bash
pip install -r requirements.txt
python data/generate_data.py      # create the sample data
python daily_report.py            # morning report, no API key needed
pytest -q                         # run the tests

cp .env.example .env              # add your ANTHROPIC_API_KEY
python -m agent.agent             # chat with the agent
python daily_report.py --ai       # report + Claude summary
```

To run the report every morning, schedule `python daily_report.py --ai` with cron, Windows Task Scheduler or an automation tool such as n8n.

## 6. Next steps

- Read stock from the store's real system instead of CSV
- Send the morning report by e-mail or WhatsApp
- Track the success metrics above for a month and compare with the manual process

---

**Juliana Marques Santos** · Data Science (EBAC) · [github.com/Jums28](https://github.com/Jums28)
