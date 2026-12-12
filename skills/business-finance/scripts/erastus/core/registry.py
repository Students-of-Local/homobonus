"""The one interface every skill uses to expose tools.

A skill module defines `TOOLS: list[Tool]`. The Hermes plugin, the CLI and the eval harness all
read the same list, so a tool behaves the same whichever runtime calls it. Handlers take a dict
of arguments and a session dict (state kept between calls in one conversation) and return a
JSON-safe dict. A handler never raises for bad input: it returns {"error": ...} that says how
to fix the call, because small models recover from a precise message and not from a stack trace.
"""

from __future__ import annotations

import importlib
import json
from dataclasses import dataclass, field
from typing import Callable

# Every skill that ships tools. Adding a skill is one line here plus its package.
SKILL_MODULES = [
    "erastus.finance.taxes.tools",
    "erastus.finance.budgeting.tools",
    "erastus.finance.debts.tools",
    "erastus.finance.savings.tools",
    "erastus.finance.giving.tools",
    "erastus.finance.income.tools",
    "erastus.finance.aid.tools",
    "erastus.careers.tools",
]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Callable[[dict, dict], dict]
    toolset: str = "erastus"
    required: list[str] = field(default_factory=list)

    def schema(self) -> dict:
        """OpenAI / Ollama function-calling schema."""
        params = {"type": "object", "properties": self.parameters, "additionalProperties": False}
        if self.required:
            params["required"] = list(self.required)
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": params}}

    def call(self, args: dict | None, session: dict) -> dict:
        args = args or {}
        unknown = sorted(set(args) - set(self.parameters))
        if unknown:
            return {"error": f"unknown argument(s) {unknown}; allowed: {sorted(self.parameters)}"}
        missing = [k for k in self.required if args.get(k) in (None, "")]
        if missing:
            return {"error": f"missing required argument(s) {missing}"}
        try:
            return self.handler(args, session)
        except (TypeError, ValueError, KeyError) as e:
            return {"error": f"{type(e).__name__}: {e}. Check the argument types against the tool schema."}


def num(desc: str) -> dict:
    return {"type": "number", "description": desc}


def integer(desc: str) -> dict:
    return {"type": "integer", "description": desc}


def text(desc: str, enum: list[str] | None = None) -> dict:
    d = {"type": "string", "description": desc}
    if enum:
        d["enum"] = enum
    return d


def boolean(desc: str) -> dict:
    return {"type": "boolean", "description": desc}


def array(desc: str, items: dict) -> dict:
    return {"type": "array", "description": desc, "items": items}


def all_tools(skills: list[str] | None = None) -> list[Tool]:
    out = []
    for mod in SKILL_MODULES:
        if skills and not any(mod.endswith(f".{s}.tools") or mod.endswith(f".{s}") or f".{s}." in mod for s in skills):
            continue
        try:
            module = importlib.import_module(mod)
        except ModuleNotFoundError as e:
            if e.name and mod.startswith(e.name):
                continue  # a listed skill slot that has no package yet
            raise
        out.extend(module.TOOLS)
    return out


def by_name(tools: list[Tool]) -> dict[str, Tool]:
    return {t.name: t for t in tools}


def dumps(result: dict) -> str:
    return json.dumps(result, default=str, sort_keys=True)
