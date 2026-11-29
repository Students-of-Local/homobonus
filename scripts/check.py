#!/usr/bin/env python3
"""Deterministic repository validator for Students-of-Local/homobonus.

Uses Python 3 standard library only. Exit code 0 on pass, 1 on failure.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]

PLUGIN_MANIFESTS = (
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
)
MARKETPLACE_MANIFESTS = (
    ".claude-plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
)

# SHA-256 digests of forbidden private identifiers (kept hashed so no private strings
# appear in plaintext in the public repository).
BLOCKED_TOKEN_HASHES = frozenset(
    {
        "7d5a682016186a9e125e50d4ead07a9a2e3d486f64927ea8be67aade5959f1db",
        "35439a950f2fb1d709396627caee44b5f820d8a5bba01500e797a137f3480f8a",
        "b971c4aca5ce39e817a5aaf9ebb62971bff86cd03693f849badd19c63e948798",
        "bb603517e6a3e6c063dd2181be976d45f8556f3a6f4e6059ff534f4935c58aff",
        "ed095b50d30a9cfc41b4e983d666337ead7a3b4915bc8457aee284abb6c85a8a",
        "3fd08a1bcba98058dd4b557b27174713bdc1b5428b566078a8a47fd02ed23149",
        "a6b78c3080f6587975d33fcd8eba2336896589dd379848f2228f4d067cc43e5a",
        "9ba3ef7430a1f9836442373fc219e2ac61826b64442577bb27dd1866c7dc62b6",
        "c8c34e5b60cf28b7c13d2f77848345bf9501f472976850d72bade31b8cf87ee8",
        "7f254086775a14a848449fd32ef1affc9b7b0170330bf82deacd6a9f3a13b3ff",
        "84d2129c17b3b82604f758545d5e84710e7aeca276d17b1fd9b5d5cf35b393ce",
    }
)

# Built dynamically so generic path-leak detection does not embed literal user paths.
LOCAL_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z0-9_])/" + r"Users/"),
    re.compile(r"(?<![A-Za-z0-9_])/" + r"home/"),
)

EM_EN_DASH_RE = re.compile(r"[\u2013\u2014]")
SKILL_REF_RE = re.compile(r"(?<![A-Za-z0-9_./-])(skills/[a-z0-9-]+/(?:SKILL\.md|(?:references|templates|scripts)/[A-Za-z0-9._-]+))")
LOCAL_ASSET_REF_RE = re.compile(r"(?<![A-Za-z0-9_./-])((?:references|templates|scripts)/[A-Za-z0-9._-]+)")
TOKEN_ALNUM_RE = re.compile(r"[a-z0-9]+")
TOKEN_ALPHA_RE = re.compile(r"[a-z]+")

DESCRIPTION_MAX_CHARS = 1024
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv"}


def parse_front_matter(text: str) -> dict[str, str]:
    """Parse simple YAML front matter (supports single-line and >- / |- block scalars)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing opening '---' front matter delimiter")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("missing closing '---' front matter delimiter")

    fm_lines = lines[1:end_idx]
    data: dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            raise ValueError(f"invalid front matter line: {line!r}")
        key, raw_val = match.group(1), match.group(2).strip()
        if raw_val in (">-", ">", "|-", "|"):
            fold = raw_val.startswith(">")
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith("  ") or fm_lines[i].strip() == ""):
                block.append(fm_lines[i].strip())
                i += 1
            joined = " ".join(p for p in block if p) if fold else "\n".join(block).strip()
            data[key] = joined.strip()
        else:
            if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ("'", '"'):
                raw_val = raw_val[1:-1]
            data[key] = raw_val
            i += 1
    return data


def strip_code_fences(text: str) -> str:
    """Return text with fenced code blocks (``` or ~~~) removed."""
    out: list[str] = []
    in_fence = False
    fence_char = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if not in_fence and (stripped.startswith("```") or stripped.startswith("~~~")):
            in_fence = True
            fence_char = stripped[:3]
            continue
        if in_fence and stripped.startswith(fence_char):
            in_fence = False
            fence_char = ""
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def iter_repo_text_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def _is_blocked_text(text: str, extra_blocked_hashes: frozenset[str] = frozenset()) -> list[str]:
    hits: list[str] = []
    all_hashes = BLOCKED_TOKEN_HASHES | extra_blocked_hashes

    for pattern in LOCAL_PATH_PATTERNS:
        if pattern.search(text):
            hits.append(f"local path match ({pattern.pattern})")

    lower = text.lower()
    seen_tokens = set(TOKEN_ALNUM_RE.findall(lower)) | set(TOKEN_ALPHA_RE.findall(lower))
    for tok in sorted(seen_tokens):
        digest = hashlib.sha256(tok.encode("utf-8")).hexdigest()
        if digest in all_hashes:
            hits.append(f"blocked private identifier (sha256:{digest[:12]})")
    return hits


def run_checks(root: Path = REPO_ROOT, extra_blocked_tokens: Iterable[str] = ()) -> list[str]:
    errors: list[str] = []
    extra_hashes = frozenset(
        hashlib.sha256(tok.lower().encode("utf-8")).hexdigest() for tok in extra_blocked_tokens
    )

    # 1. Root SKILL.md == skills/homobonus/SKILL.md
    root_skill = root / "SKILL.md"
    router_skill = root / "skills" / "homobonus" / "SKILL.md"
    if not root_skill.is_file():
        errors.append("missing root SKILL.md")
    if not router_skill.is_file():
        errors.append("missing skills/homobonus/SKILL.md")
    if root_skill.is_file() and router_skill.is_file():
        if root_skill.read_bytes() != router_skill.read_bytes():
            errors.append("root SKILL.md is not byte-identical to skills/homobonus/SKILL.md")

    # 2 & 3. Validate every skills/*/SKILL.md front matter and referenced paths
    skills_dir = root / "skills"
    skill_files = sorted(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
    if not skill_files:
        errors.append("no skills/*/SKILL.md files found")

    for skill_file in skill_files:
        rel = skill_file.relative_to(root)
        skill_dir = skill_file.parent
        text = skill_file.read_text(encoding="utf-8")

        try:
            fm = parse_front_matter(text)
        except ValueError as exc:
            errors.append(f"{rel}: {exc}")
            continue

        name = fm.get("name", "")
        desc = fm.get("description", "")
        if name != skill_dir.name:
            errors.append(f"{rel}: front matter name {name!r} != directory name {skill_dir.name!r}")
        if not desc:
            errors.append(f"{rel}: empty description")
        else:
            if len(desc) > DESCRIPTION_MAX_CHARS:
                errors.append(
                    f"{rel}: description length {len(desc)} exceeds {DESCRIPTION_MAX_CHARS} chars"
                )
            if not desc.startswith("Use when"):
                errors.append(f"{rel}: description must start with 'Use when'")

        # Check routed skills/<name>/... paths
        for ref in sorted(set(SKILL_REF_RE.findall(text))):
            if not (root / ref).is_file():
                errors.append(f"{rel}: referenced file does not exist: {ref}")

        # Check local references/templates/scripts paths
        for ref in sorted(set(LOCAL_ASSET_REF_RE.findall(text))):
            # Skip matches that are part of an already-checked skills/<name>/<ref> path
            if (skill_dir / ref).is_file() or (root / ref).is_file():
                continue
            errors.append(f"{rel}: referenced asset does not exist: {ref}")

    # 4. Zero em/en dashes outside code fences in every SKILL.md and references/*.md
    dash_targets: list[Path] = []
    if root_skill.is_file():
        dash_targets.append(root_skill)
    dash_targets.extend(skill_files)
    if skills_dir.is_dir():
        dash_targets.extend(sorted(skills_dir.glob("*/references/*.md")))
    for doc_name in ("README.md", "SECURITY.md", "CONTRIBUTING.md"):
        doc_path = root / doc_name
        if doc_path.is_file():
            dash_targets.append(doc_path)

    for md_file in dash_targets:
        stripped = strip_code_fences(md_file.read_text(encoding="utf-8"))
        if EM_EN_DASH_RE.search(stripped):
            errors.append(f"{md_file.relative_to(root)}: contains em or en dash outside code fence")

    # 5. Zero private-info strings across all repo text files
    for file_path in iter_repo_text_files(root):
        rel = file_path.relative_to(root)
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for hit in _is_blocked_text(content, extra_blocked_hashes=extra_hashes):
            errors.append(f"{rel}: privacy check failed: {hit}")

    # 6. Validate plugin and marketplace JSON manifests
    for rel_path in PLUGIN_MANIFESTS:
        manifest = root / rel_path
        if not manifest.is_file():
            errors.append(f"missing plugin manifest: {rel_path}")
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel_path}: invalid JSON ({exc})")
            continue
        if data.get("name") != "homobonus":
            errors.append(f"{rel_path}: expected name == 'homobonus', got {data.get('name')!r}")

    for rel_path in MARKETPLACE_MANIFESTS:
        manifest = root / rel_path
        if not manifest.is_file():
            errors.append(f"missing marketplace manifest: {rel_path}")
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel_path}: invalid JSON ({exc})")
            continue
        plugins = data.get("plugins")
        if not isinstance(plugins, list) or not any(
            isinstance(p, dict) and p.get("name") == "homobonus" for p in plugins
        ):
            errors.append(f"{rel_path}: plugins list must contain an entry with name == 'homobonus'")

    return errors


def main() -> int:
    errors = run_checks(REPO_ROOT)
    if errors:
        print(f"FAIL ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    skill_count = len(list((REPO_ROOT / "skills").glob("*/SKILL.md")))
    print(
        f"OK: {skill_count} skills, {len(PLUGIN_MANIFESTS) + len(MARKETPLACE_MANIFESTS)} "
        "plugin manifests, all references, typography, and privacy checks passed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
