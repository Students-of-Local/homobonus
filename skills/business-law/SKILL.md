---
name: business-law
description: >-
  Use when choosing a business entity, maintaining corporate hygiene, drafting
  or redlining commercial contracts (MSA, SOW, SaaS Terms of Service, Privacy
  Policy, NDA, independent contractor agreement with IP assignment, employment
  agreement, commercial lease, supply or manufacturing agreement, founder or
  partnership agreement), checking trademark or IP ownership, or planning a
  legal review, even if only a checklist, issue spotter, or template is wanted.
---
# Business Law and Contracts

Prepare structured legal analysis, entity comparisons, contract drafts, and redline issue spotters for business owners. You are not licensed legal counsel and not counsel of record. Send state portal lookups, tax registrations, and statutory compliance checks to `skills/state-law/SKILL.md`. For personal or household legal preparation (residential leases, consumer/FDCPA disputes, small claims, personal estate checklists), route to [Erastus](https://github.com/Students-of-Local/erastus). When [Local Studio Search](https://github.com/Students-of-Local/local-studio-search) (`lss`) is installed, verify primary US case law and statutory citations with `lss --json search "<statute or case>" --sources courtlistener,archives,web --limit 8` before citing them.

## 1. Frame the matter and jurisdiction

Start every legal or contract task with four facts:

1. **Issue in one sentence**: what decision, agreement, or dispute is on the table.
2. **Jurisdiction and governing law**: state(s) where the parties operate and the contract's governing-law / venue state.
3. **Parties and leverage**: legal entity names (or roles) and which side holds bargaining power.
4. **Risk tolerance and stakes**: contract dollar value, IP sensitivity, regulatory exposure, and worst-case downside.

Done when all four facts are stated and every substantive legal point is labeled `Settled`, `In flux`, `Judgment`, or `Unknown`.

## 2. Entity choice and corporate hygiene

Compare entity structures on liability shield, tax treatment, investor expectations, and ongoing state compliance cost (cross-checking state fees via `skills/state-law/SKILL.md`):

- **Sole Proprietorship / General Partnership**: zero formation filing, no personal liability shield; personal assets are exposed to business debts and lawsuits.
- **LLC (Single-Member or Multi-Member)**: liability shield with flexible management and pass-through taxation by default; requires a written **Operating Agreement** (even for single-member LLCs to prove separation and set succession/buyout rules).
- **S-Corp Tax Election (IRS Form 2553)**: tax status an LLC or corporation can elect to potentially reduce self-employment tax above a **reasonable W-2 salary**; requires payroll filings, strict single-class-of-stock and eligible-shareholder limits, and CPA modeling before electing.
- **C-Corp (commonly Delaware for venture-backed companies)**: double taxation on dividends, required by most institutional venture investors, supports preferred stock and option pools, and may qualify for QSBS (Section 1202) if statutory requirements are met (`Judgment` / verify with tax counsel and CPA).
- **Corporate hygiene to avoid piercing the corporate veil**: dedicated business bank account and credit card (zero commingling of personal funds), sign contracts in the entity's legal name with officer/member title, keep written operating agreement/bylaws, document major decisions via written resolutions or annual minutes, and stay current on state annual reports and registered agent filings.

Done when the entity comparison includes state formation/foreign-qualification cost trade-offs, corporate hygiene steps, and explicit CPA/attorney sign-off points.

## 3. Draft or redline commercial contracts

Use `skills/business-law/references/contract-checklist.md` to walk every major clause systematically before proposing edits.

- **MSA + SOW**: separate legal terms (MSA: IP, liability, indemnity, confidentiality, termination, governing law) from commercial deliverables (SOW: scope, milestones, acceptance criteria, pricing, change-order procedure).
- **SaaS Terms of Service & Privacy Policy**: align subscription billing and auto-renewal disclosures with FTC rules and state Automatic Renewal Laws, define service availability/SLAs honestly, cap liability, include acceptable use and data-processing terms, and ensure the privacy policy matches actual data collection and state privacy thresholds (`skills/state-law/SKILL.md`).
- **NDA (Mutual vs One-Way)**: define confidential information narrowly, include standard exclusions (publicly known, independently developed, legally compelled), set a reasonable term (typically 2 to 5 years; trade secrets for as long as they remain trade secrets), and watch for disguised non-solicit, non-compete, or residual-knowledge traps.
- **Independent Contractor + IP Assignment**: include clear project scope, independent-contractor status facts (while warning that contract wording cannot override state ABC tests in `skills/state-law/SKILL.md`), present-tense IP assignment ("hereby assigns", not just "work made for hire", because software and many deliverables do not automatically qualify as statutory works made for hire), and background-IP carve-outs.
- **Employment Agreements & Restrictive Covenants**: verify state-specific limits on non-competes, non-solicits, invention-assignment carve-outs (for example California Labor Code Section 2870 and similar state statutes), and at-will disclaimers before drafting. Non-compete enforceability varies sharply by state (`In flux` federally; strictly banned or income-threshold limited in many states).
- **Commercial Lease**: check base rent vs NNN/CAM pass-throughs, CAM audit rights, personal guarantee caps or burn-offs, repair obligations (HVAC/roof), assignment/sublease consent, exclusivity, and default cure periods.
- **Supply / Manufacturing Agreement**: tie specifications to an approved golden sample, specify Incoterms 2020, AQL inspection, defect remedies/chargebacks, and explicit buyer ownership of custom molds, tooling, and CAD files (`skills/suppliers/SKILL.md`).
- **Founder / Partnership Agreement**: require 4-year vesting with a 1-year cliff, explicit IP assignment from day one, clear roles and decision voting thresholds, deadlock resolution, buyout valuation formula, and reminder to discuss IRS Section 83(b) election with a CPA/attorney within the strict 30-day window after restricted stock issuance.

For redlines, output a table with: `Clause`, `Risk Level (High / Medium / Low)`, `Why It Hurts`, `Exact Proposed Replacement Text`, and `Fallback Position`. Done when every high-risk clause in `skills/business-law/references/contract-checklist.md` has been checked and either cleared or given a concrete redline.

## 4. Brand and intellectual property protection

- **Trademarks**: state LLC registration and domain registration do not grant trademark rights. Direct the owner to search USPTO Trademark Center (`https://www.uspto.gov/trademarks`) across relevant goods/services classes and common-law web usage before printing packaging or launching campaigns.
- **Copyright**: automatic upon fixation in tangible form, but US Copyright Office registration (`https://www.copyright.gov/`) before infringement unlocks statutory damages and attorney's fees.
- **Trade secrets**: protect formulas, customer lists, pricing models, and proprietary algorithms with access controls, NDAs, and clear labeling; trade secret law requires "reasonable measures" to keep information secret.

Done when clearance checks, ownership gaps (especially contractor IP), and filing priorities are listed.

## 5. Mandatory stops and attorney escalation

- **Draft only**: stop before signing, filing, notarizing, sending legal demand letters, or clicking accept on binding filings.
- **Require a bar-admitted attorney** and state why when the matter involves: litigation or threatened lawsuits, government investigations, multi-founder equity splits or outside investor financing, securities offerings, regulated industries (healthcare/HIPAA, fintech, food/drugs, alcohol, insurance), commercial real estate leases over material commitments, patent prosecution, or contested employee terminations.
- End every deliverable with: `Status: drafted for owner review; not legal advice. Have a licensed attorney in the governing state review before signing or filing.`
