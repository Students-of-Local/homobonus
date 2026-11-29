# Contributing to Homobonus

Contributions are welcome for clearer state-system lookup guidance, tighter contract and finance checklists, bug fixes in `biz_calc.py`, and stronger tests.

## Standards

1. **Keep it nationwide and primary-source grounded.** State-specific examples must clearly show they are examples, not nationwide defaults. Link to official `.gov` agencies and remind agents to verify live rates, thresholds, and deadlines with read dates.
2. **Follow Agent Skills conventions.** Every skill under `skills/<name>/SKILL.md` must include YAML front matter with `name` matching its directory and `description` starting with `Use when` under 1024 characters. Keep descriptions focused on trigger situations rather than summarizing workflow steps.
3. **Keep steps verifiable.** Every procedure step should end on a concrete completion condition an agent can check. Put reference tables that only some branches need in `references/` behind a pointer.
4. **Plain prose.** Write plain, direct American English with short sentences. Do not use em dashes or en dashes.
5. **No private data.** Never commit personal names, client records, account numbers, SSNs, EINs, local machine paths, or credentials.

## Local Checks

Run the validator and unit tests before opening a pull request:

```bash
python3 scripts/check.py
python3 -m unittest discover -s tests
```

Whenever you edit `skills/homobonus/SKILL.md`, copy it to the repository root `SKILL.md` so both files remain byte-identical:

```bash
cp skills/homobonus/SKILL.md SKILL.md
```

## Pull Requests

Keep each pull request focused on one change. Include what you verified and the exact command outputs from `scripts/check.py` and `unittest`.
