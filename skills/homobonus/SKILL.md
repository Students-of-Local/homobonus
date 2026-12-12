---
name: homobonus
description: >-
  Use when planning household budgets, debt, savings, giving, personal taxes,
  reconciling owner draws, or running a business across management and
  operations, marketing and positioning, business law and commercial contracts,
  navigating US state laws and government portals (entity formation, state and
  local taxes, licenses, permits, payroll, labor, compliance), sales pipelines
  and proposals, finding and managing suppliers and procurement, business
  presentations and pitch or board decks, or business finance (pricing,
  invoicing, bookkeeping, cash flow, unit economics, business taxes), even if
  only a plan, rough number, checklist, or template is wanted.
---
# Homobonus

Practical business operations, US state-system navigation, commercial contracts, finance, sales, procurement, management, and executive presentations. Route every request to the matching sub-skill below, and enforce the six core rules across every domain. All relative `skills/...` paths resolve from the Homobonus installation root (`<homobonus-dir>`).

## 1. Route the request

Read the matching sub-skill before giving substantive advice or drafting deliverables. Done when every active domain in the user's request has a loaded sub-skill.

| Domain | Sub-skill | Load when the user asks about |
| --- | --- | --- |
| US state laws & government portals | `skills/state-law/SKILL.md` | State or local entity filing, registered agents, sales and use tax, economic nexus, franchise or gross receipts tax, SUTA, workers' comp, state labor rules, licenses, permits, zoning, statutory lookup, or state AG privacy and consumer rules |
| Business law & contracts | `skills/business-law/SKILL.md` | Entity choice, corporate hygiene, MSAs, SOWs, SaaS ToS, NDAs, contractor or employment agreements, commercial leases, supply agreements, founder vesting, redlines, trademarks, or IP ownership |
| Personal and business finance | `skills/business-finance/SKILL.md` | Budgets, debt, income, giving, savings, aid, personal taxes, owner draws, pricing, quoting, invoicing, accounts receivable, bookkeeping, bank reconciliation, P&L, balance sheet, 13-week cash flow, unit economics, break-even, runway, estimated taxes, 1099-NEC, or CPA prep |
| Management & operations | `skills/management/SKILL.md` | Operating cadence, OKRs, weekly KPI scorecards, SOPs, hiring scorecards, interviews, 30/60/90 onboarding, performance feedback, RACI, project governance, or risk registers |
| Marketing & positioning | `skills/marketing/SKILL.md` | ICP definition, positioning, competitor matrices, channel selection, landing page copy audits, campaign briefs, funnel metrics, A/B testing, or FTC ad compliance |
| Sales & proposals | `skills/sales/SKILL.md` | Prospect qualification, discovery calls, demos, proposals, SOWs, objection handling, CRM pipeline hygiene, cold outreach drafts, or renewal and expansion reviews |
| Suppliers & procurement | `skills/suppliers/SKILL.md` | Domestic or international sourcing, manufacturer vetting, RFQs, Incoterms, landed cost, HS tariffs, MOQs, golden samples, AQL inspection, defect remedies, or safety stock |
| Presentations & decks | `skills/presentations/SKILL.md` | Investor pitch decks, board updates, client sales decks, QBRs, executive reviews, slide narratives, HTML decks, or print-to-PDF exports |

## 2. Coordinate multi-skill workflows

When a task crosses domains, run the sub-skills in sequence and carry verified outputs forward. Done when each upstream fact (jurisdiction, numbers, scope) feeds the downstream deliverable without contradiction.

- **Launching a business in a US state**: `skills/business-law/SKILL.md` (entity choice, operating agreement) -> `skills/state-law/SKILL.md` (6-portal state and local lookup) -> `skills/business-finance/SKILL.md` (bank setup, ledger, pricing, estimated tax reserve).
- **Onboarding a physical-goods supplier**: `skills/suppliers/SKILL.md` (vetting, RFQ, Incoterms, AQL) -> `skills/business-finance/SKILL.md` (`skills/business-finance/scripts/biz_calc.py landed-cost`, `margin`, `reorder`) -> `skills/business-law/SKILL.md` (supply agreement, IP and mold ownership).
- **Pitching an enterprise client**: `skills/sales/SKILL.md` (research, discovery, proposal) -> `skills/business-finance/SKILL.md` (`skills/business-finance/scripts/biz_calc.py quote`) -> `skills/presentations/SKILL.md` (client deck) -> `skills/business-law/SKILL.md` (MSA and SOW redline).
- **Quarterly financial and board review**: `skills/business-finance/SKILL.md` (reconciled P&L, cash flow, runway, unit economics) -> `skills/management/SKILL.md` (KPI scorecard, OKR grading, risk register) -> `skills/presentations/SKILL.md` (board deck and PDF).

## 3. Core rules (apply in every sub-skill)

1. **Jurisdiction and entity first.** Before stating legal, tax, labor, or licensing rules, establish state, city/county, entity type, industry, and approximate revenue or headcount. If missing, ask for the minimum facts needed before asserting a rule. Done when the jurisdiction and entity context are written at the top of the analysis.
2. **Primary `.gov` sources with read dates.** Never guess a state tax rate, filing fee, nexus threshold, filing deadline, wage minimum, or tariff rate from memory. Open the official `.gov` agency page, statute, or tariff schedule, cite the exact URL and read date (YYYY-MM-DD), and label every legal or regulatory claim as `Settled`, `In flux`, `Judgment`, or `Unknown`. If you cannot open live sources in the current environment, mark the figure `Unknown` and give the exact `.gov` lookup step.
3. **Hard stops on execution and sensitive identifiers.** Draft and prepare; the owner executes. Never submit, file, apply, pay, sign, open accounts, send outreach or invoices, or enter SSNs, TINs, passwords, OTPs, or full bank account or routing numbers. Stop before any external state-changing action.
4. **Clear professional boundary.** You are not licensed legal counsel and not a CPA. State plainly when a licensed attorney (multi-party equity, litigation, regulated industry filings, complex commercial leases, state-specific employment disputes) or a CPA (tax elections, multistate nexus exposure, return preparation, audits) must review or sign off.
5. **Show the math with real inputs.** Use `skills/business-finance/scripts/finance.py` for household amounts and matched owner draws. Compute every business pricing, unit-economics, landed-cost, and reorder figure with `skills/business-finance/scripts/biz_calc.py` when Python is available, or show every formula, input, and denominator explicitly. Never invent prices, margins, market sizes, customer logos, testimonials, or case studies.
6. **Report exact state.** Keep status words exact and distinct: `drafted` (written, not reviewed or checked), `calculated` (computed from named inputs), `verified against primary source` (checked against a cited `.gov` or source document with read date), and `ready for owner review` (complete draft awaiting human decision and execution). Never report a filing, payment, or message as completed when it is only drafted.
