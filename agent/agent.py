"""Pharmacy Ops Agent: a Claude tool-use loop with a human in the loop.

Run:
    python -m agent.agent
Then ask things like:
    "O que preciso repor hoje?"
    "Como foram as vendas da última semana?"
    "Tem algum produto perto do vencimento?"
"""
from __future__ import annotations

import json
import os

from anthropic import Anthropic
from dotenv import load_dotenv

from agent.tools import TOOL_SCHEMAS, TOOLS, create_purchase_order

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")

SYSTEM_PROMPT = """You are an operations assistant for the manager of a single pharmacy store.
Answer in the same language the manager uses (usually Brazilian Portuguese).

Rules:
- Every number you state must come from a tool result. Never estimate or invent figures.
- Be short and practical: the manager is on the shop floor. Lead with what needs action today.
- Prescription-only drugs (category contains "receita") need the pharmacist's sign-off: say so.
- You may PROPOSE a purchase order, but only call create_purchase_order when the manager
  asks for it. The program will ask the manager to approve before anything is saved.
- If a question is outside stock, sales, expiry or purchasing, say it is out of scope.
"""


def ask_approval(items: list[dict]) -> str | None:
    """Human-in-the-loop gate before any purchase order is saved."""
    print("\n--- Purchase order waiting for approval ---")
    for it in items:
        print(f"  {it['qty']:>4} x {it['name']} ({it['supplier']})")
    name = input("Approve? Type your name to approve, or press Enter to reject: ").strip()
    return name or None


def run_tool(name: str, args: dict) -> str:
    if name == "create_purchase_order":
        approver = ask_approval(args["items"])
        if not approver:
            return json.dumps({"status": "rejected_by_manager"})
        return json.dumps(create_purchase_order(args["items"], approver), ensure_ascii=False)
    result = TOOLS[name](**args)
    return json.dumps(result, ensure_ascii=False, default=str)


def chat() -> None:
    load_dotenv()
    client = Anthropic()  # reads ANTHROPIC_API_KEY
    messages: list[dict] = []
    print("Pharmacy Ops Agent. Type 'sair' to exit.\n")
    while True:
        user = input("Gerente> ").strip()
        if user.lower() in {"sair", "exit", "quit"}:
            break
        messages.append({"role": "user", "content": user})

        while True:  # agent loop: keep going while Claude asks for tools
            resp = client.messages.create(model=MODEL, max_tokens=1500, system=SYSTEM_PROMPT,
                                          tools=TOOL_SCHEMAS, messages=messages)
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason != "tool_use":
                break
            results = []
            for block in resp.content:
                if block.type == "tool_use":
                    print(f"  [tool] {block.name}({json.dumps(block.input, ensure_ascii=False)})")
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": run_tool(block.name, block.input)})
            messages.append({"role": "user", "content": results})

        text = "".join(b.text for b in resp.content if b.type == "text")
        print(f"\nAgente> {text}\n")


if __name__ == "__main__":
    chat()
