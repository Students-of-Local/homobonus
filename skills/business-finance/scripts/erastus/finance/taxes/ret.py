"""The return being built: lines, the citation behind each, and flags for the human reviewer."""

from __future__ import annotations

from dataclasses import dataclass, field

LEVELS = ("refuse", "review", "info")


@dataclass
class Flag:
    level: str
    code: str
    message: str
    cite: str = ""

    def as_dict(self) -> dict:
        return {"level": self.level, "code": self.code, "message": self.message, "cite": self.cite}


@dataclass
class Return:
    year: int
    lines: dict[str, int] = field(default_factory=dict)
    cites: dict[str, str] = field(default_factory=dict)
    flags: list[Flag] = field(default_factory=list)
    notes: dict[str, str] = field(default_factory=dict)

    def set(self, key: str, value, cite: str = "") -> int:
        v = int(value)
        self.lines[key] = v
        if cite:
            self.cites[key] = cite
        return v

    def get(self, key: str, default: int = 0) -> int:
        return self.lines.get(key, default)

    def flag(self, level: str, code: str, message: str, cite: str = "") -> None:
        assert level in LEVELS
        if not any(f.code == code and f.message == message for f in self.flags):
            self.flags.append(Flag(level, code, message, cite))

    @property
    def outcome(self) -> str:
        if any(f.level == "refuse" for f in self.flags):
            return "needs_human"
        if any(f.level == "review" for f in self.flags):
            return "prepared_with_flags"
        return "prepared"

    def as_dict(self) -> dict:
        return {
            "year": self.year,
            "outcome": self.outcome,
            "status": "PREPARED ONLY. Not filed. A person must review, sign and file every return.",
            "lines": dict(self.lines),
            "flags": [f.as_dict() for f in self.flags],
            "cites": dict(self.cites),
        }
