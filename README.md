<p align="center"><img src="brand/logo.svg" width="96" alt="Ivo geometric scales mark"></p>

# Ivo

An open-source Agent Skills suite and deterministic calculator toolkit for running a real business: US state-law and government portal navigation across all 50 states and DC, commercial contracts, personal and business finance, management, marketing, sales, supplier procurement, and executive presentations.

Built for AI assistants that should verify primary `.gov` rules, compute numbers instead of eyeballing them, and stop before signing, filing, spending, or sending.

## 1-Minute Install & Quickstart

```sh
npx skills add Students-of-Local/ivo
```

Or clone and verify offline:

```sh
git clone https://github.com/Students-of-Local/ivo.git && cd ivo && python3 scripts/check.py && python3 -m unittest discover -s tests -v
```

## What Is Included

| Skill | Path | What It Covers |
| --- | --- | --- |
| **Router** | [`skills/ivo/SKILL.md`](skills/ivo/SKILL.md) (mirrored at [`SKILL.md`](SKILL.md)) | Domain routing, multi-skill workflows, and 6 mandatory guardrails |
| **US State Law** | [`skills/state-law/SKILL.md`](skills/state-law/SKILL.md) | 6-portal lookup blueprint for any US state + DC (SOS, Revenue/Nexus, Labor/SUTA/Workers' Comp, Licenses/Zoning, Primary Statutes, AG Privacy/Auto-Renewal) + federal agencies |
| **Business Law** | [`skills/business-law/SKILL.md`](skills/business-law/SKILL.md) | Entity choice, corporate hygiene, MSA/SOW/SaaS/NDA/contractor/employment/lease/supply/founder contract drafting and redlines, trademarks, IP |
| **Personal and Business Finance** | [`skills/business-finance/SKILL.md`](skills/business-finance/SKILL.md) | Household budgets, debt, savings, giving, taxes, owner draws, pricing, quotes, invoicing, bookkeeping, bank reconciliation, 13-week cash flow, unit economics, estimated taxes, 1099-NEC, CPA handoff + `biz_calc.py` |
| **Management** | [`skills/management/SKILL.md`](skills/management/SKILL.md) | Annual plans, quarterly OKRs, weekly KPI scorecards, SOPs, hiring scorecards, interviews, 30/60/90 onboarding, RACI, risk registers |
| **Marketing** | [`skills/marketing/SKILL.md`](skills/marketing/SKILL.md) | ICP, positioning, honest competitor matrices, channel guardrails, landing-page audits, campaign briefs, funnels, A/B tests, FTC/CAN-SPAM checks |
| **Sales** | [`skills/sales/SKILL.md`](skills/sales/SKILL.md) | Prospect qualification, pre-call research, discovery ladders, tailored demos, proposals/SOWs, objection handling, CRM hygiene, draft-only cold outreach |
| **Suppliers** | [`skills/suppliers/SKILL.md`](skills/suppliers/SKILL.md) | Domestic/international sourcing, factory vetting, RFQs, Incoterms 2020, landed cost, USITC tariffs, golden samples, AQL inspection, dual sourcing, reorder points |
| **Presentations** | [`skills/presentations/SKILL.md`](skills/presentations/SKILL.md) | Pitch decks, board updates, client decks, QBRs, Pyramid Principle outlines, 16:9 HTML template, and PDF export script |

## Install

### Claude Code
```bash
claude plugin marketplace add Students-of-Local/ivo
claude plugin install ivo@students-of-local
```

### Antigravity / Codex / Cursor (local clone)
Clone the repository and point your assistant's skills or plugins folder at `skills/` (or install from the repo's `.codex-plugin/plugin.json` or `.cursor-plugin/plugin.json` manifest):

```bash
git clone https://github.com/Students-of-Local/ivo.git
```

### Plain Chat Assistants
Upload or paste root `SKILL.md` plus whichever `skills/<domain>/SKILL.md` file matches your task (for example `skills/state-law/SKILL.md` + `skills/state-law/references/us-state-systems.md`).

## Household and business cash

The finance skill includes the MIT-licensed Erastus personal calculators. Python 3.11 or newer runs the household tools offline. The batch entry point omits all return-intake tools and the two tools that require a populated return. Tax preparation requires a separate host that captures user messages independently of model output. Each batch starts empty. Keep source documents private and pass only the fields needed on stdin. For example, two calls convert biweekly take-home pay into monthly income.

```sh
finance=skills/business-finance/scripts/finance.py
python3 "$finance" schema budget_add_income
python3 "$finance" batch <<'JSON'
[{"tool":"budget_add_income","args":{"name":"Job","amount":900,"frequency":"biweekly"}},{"tool":"budget_summary","args":{}}]
JSON
python3 "$finance" reconcile <<'JSON'
{"sales":"1000","business_costs":"100","draw_paid":"200","outside_income":"50","home_costs":"80","draw_received":"200"}
JSON
```

The second example shows $700 more in the business and $170 more at home. The $200 draw cancels out of the $870 combined change. Mismatched draws stop the calculation. A rejected batch prints only an error and exits 2. Read the finance card for limits on tax years and jurisdictions.

For repeated checks, see [Research and resume a cash mismatch](skills/business-finance/SKILL.md#research-and-resume-a-cash-mismatch). The opt-in local job records the month, source hashes, row locators and recent failures. Use an access-controlled directory outside the repository. The one-shot calculator still writes no ledger state.

## Deterministic Finance CLI (`biz_calc.py`)

`skills/business-finance/scripts/biz_calc.py` runs on Python 3 standard library only (zero third-party dependencies) and supports `--json` output on every subcommand.

```bash
# Gross margin and markup
python3 skills/business-finance/scripts/biz_calc.py margin --price 120 --cost 45

# Fixed-fee service quote with 1.2x scope buffer and 50% deposit
python3 skills/business-finance/scripts/biz_calc.py quote --hours 40 --rate 150 --mode fixed --buffer 1.2 --passthrough 250

# Break-even units and revenue
python3 skills/business-finance/scripts/biz_calc.py breakeven --fixed-costs 12000 --price 80 --variable-cost 30

# Monthly burn and cash runway
python3 skills/business-finance/scripts/biz_calc.py runway --cash 180000 --monthly-revenue 25000 --monthly-expenses 40000

# SaaS unit economics (LTV, LTV:CAC, CAC payback months)
python3 skills/business-finance/scripts/biz_calc.py unit-econ --arpa 200 --gross-margin 0.80 --monthly-churn 0.03 --cac 1200 --json

# Apples-to-apples supplier landed cost and gross margin check
python3 skills/business-finance/scripts/biz_calc.py landed-cost \
  --unit-price 12.50 --quantity 1000 --freight 1800 --tariff-rate 0.15 \
  --customs-fees 450 --insurance 120 --packaging-per-unit 0.85 \
  --tooling 1500 --defect-rate 0.02 --target-price 49.00

# Inventory safety stock and reorder trigger
python3 skills/business-finance/scripts/biz_calc.py reorder \
  --daily-sales 20 --lead-time-days 30 --max-daily-sales 30 --max-lead-time-days 40 --on-hand 900
```

## Validate Locally

```bash
python3 scripts/check.py
python3 -m unittest discover -s tests -v
```

## Legal, Tax, and Execution Disclaimer

Ivo is an open-source operational guide and calculation toolkit, **not** a law firm, licensed attorney, CPA, tax preparer, or customs broker. State tax rates, nexus thresholds, filing fees, labor standards, privacy thresholds, and tariff schedules change frequently. Always verify current rules directly on official `.gov` portals and consult a licensed attorney, CPA, or customs broker in your jurisdiction before signing agreements, making tax elections, or filing with government agencies.

## License

MIT License. Copyright (c) 2026 Students of Local. See [`LICENSE`](LICENSE).

## 6-Saint Domain Boundaries, Model Floor & Default Tooling (LSS / LSB / LSC)

Ivo (`Ivo (Business & Law)`) is named after **St. Ivo**, patron of lawyers, advocates, and legal justice (formerly `Homobonus`, combining `Erastus`). Model floor: `DeepSeek-V4.1-Flash-1214` through frontier models (`<=3B` local models live in [project-90-public](https://github.com/Students-of-Local/project-90-public)).

| Saint | Easy name | Owns |
| --- | --- | --- |
| **ivo** (this pack) | Ivo (Business & Law) | Business operations, personal finance, tax, contracts, US state law, career, suppliers, legal prep |
| **hildegard** | Hildegard (Creative) | Pure creative works: posters, logos, film, animation, photo/video edits, audio, music, creative 3D |
| **kolbe** | Kolbe (Software & AI) | Software engineering, web design & UI/UX, AI/ML & agents, ultrafast perf, reliability, security |
| **dunstan** | Dunstan (Physical & Hardware) | Hardware, RTL/FPGA, KiCad PCBs/Backplane, CAD, 3D printing, DFM, BOMs, enclosures, architecture |
| **aquinas** | Aquinas (Academic) | Academic research, citations, courses, exams, flashcards, Socratic study |
| **albertus** | Albertus (Science) | Frontier chemistry, biology, physics, and mathematical/algorithmic discovery |

- **Default tooling stack:** Use **LSS** ([local-studio-search](https://github.com/Students-of-Local/local-studio-search) / `lss`) to verify primary `.gov` statutes, SOS portals, and USITC tariff schedules; use **LSB / LSC** ([local-studio-use](https://github.com/Students-of-Local/local-studio-use)) for portal lookups and PDF/deck visual checks (falling back cleanly to standard local tools).
