---
name: sales
description: >-
  Use when running B2B or B2C sales work: qualifying a prospect list,
  preparing pre-call research, writing discovery call questions, planning a
  tailored demo, drafting a client proposal or SOW, handling price or scope
  objections, cleaning up a CRM pipeline or weighted forecast, drafting cold
  outreach messages from public sources, or preparing customer renewal and
  expansion reviews, even if only a script, outreach draft, or proposal outline
  is wanted.
---
# Sales and Proposals

Move qualified buyers from verified first contact to clean, profitable agreements without hype, fake urgency, or margin-destroying discounts. Calculate every quote with `skills/business-finance/SKILL.md` (`biz_calc.py quote`), review legal terms with `skills/business-law/SKILL.md`, and build slide decks with `skills/presentations/SKILL.md`.

## 1. Qualify prospects and run pre-call research

Before writing outreach or joining a call:

1. Open at least **one primary public source** for the prospect (their website, product listing, job posting, press release, or public filing).
2. Write two lines: **Who they are** (1 sentence) and **Why our offer fits** (1 sentence grounded in a concrete public fact). If the public source does not support a real fit, stop and mark `No fit`.
3. Verify basic qualification signals: clear problem ownership, realistic budget tier, and accessible decision maker.

Done when every prospect on the list has a source URL, one verified public fact, and a clear `Fit` or `No fit` verdict.

## 2. Draft compliant cold outreach (draft only)

- Keep first messages short (under 120 words for email; 2 to 4 short sentences for direct messages).
- Lead with the **one verified public fact** (never generic flattery like "I love what your brand is building").
- State plainly what you can do, what you do not do, and **one low-friction ask** (a 15-minute fit check or permission to send a 1-page example).
- Never invent customer logos, fabricated benchmarks, fake mutual connections, or personal home addresses/emails.
- Verify CAN-SPAM compliance (accurate sender identity, truthful subject line, physical business address, clear opt-out).
- **Hard stop**: output `Source URL`, `2-sentence fit`, and `Draft message`. Never send emails, submit contact forms, or send DMs autonomously.

Done when the draft names one real public fact, makes one clear ask, and stops before sending.

## 3. Run structured discovery and tailored demos

- **Discovery question ladder** (listen 70%, talk 30%):
  1. *Current state*: how do they handle the workflow today, and what broke recently?
  2. *Quantified cost of inaction*: how much time, margin, error rate, or lost revenue does the problem cost per month?
  3. *Desired outcome & timeline*: what measurable result makes this a win, and what date drives the schedule?
  4. *Decision process & budget*: who signs, who uses it, what legal/security reviews apply, and what budget band is approved?
- **Tailored demo rule**: show only the 2 to 3 workflows tied directly to the buyer's stated pains, in the buyer's vocabulary, followed by explicit next steps (date, attendees, decision criteria). Do not give a generic feature tour.

Done when discovery notes capture pain, quantified impact, decision maker, target date, and agreed next step with a calendar date.

## 4. Draft proposals and SOWs

Structure every proposal so a busy buyer can forward it to a partner or CFO and get a clear yes:

1. **Executive Summary (half page)**: buyer's stated problem, quantified cost/opportunity, and proposed outcome.
2. **Scope and Deliverables**: bulleted, testable items with clear completion criteria.
3. **Explicit Exclusions & Assumptions**: what is out of scope, what client inputs are required, and how change orders are priced.
4. **Timeline & Milestones**: realistic dates anchored to kickoff and deposit receipt.
5. **Investment & Payment Schedule**: computed via `skills/business-finance/scripts/biz_calc.py quote` (deposit upfront + deliverable milestones; offer Good / Better / Best scope options when helpful rather than single take-it-or-leave-it pricing).
6. **Expiration Date & Next Step**: quote valid for 15 to 30 days, plus exact signature/kickoff step.

Done when every deliverable is verifiable, exclusions are explicit, and math matches `biz_calc.py quote`.

## 5. Handle objections without unapproved discounting

- Diagnose the real objection first (price vs trust vs timing vs authority) with a calm clarifying question.
- **Protect the rate**: if budget is genuinely lower than the quote, **trade scope, timeline, or payment structure** (for example phased rollout or upfront annual payment), never slash the base hourly or unit rate arbitrarily.
- Require explicit owner approval before offering any non-standard discount, extended payment terms, or SLA guarantee.

Done when the objection response preserves unit economics and names the exact trade-off.

## 6. Maintain CRM pipeline hygiene and renewals

- **Stage definitions based on buyer actions** (not seller hopes):
  - `10% Qualified`: fit verified + buyer agreed to discovery.
  - `25% Discovery Complete`: pain, impact, and decision maker confirmed.
  - `50% Proposal Reviewed`: buyer reviewed written scope and pricing live.
  - `75% Verbal / Redlines`: commercial terms agreed; contract/PO in legal or procurement review.
  - `100% Closed Won`: signed agreement + deposit received.
- Flag any deal with no dated next step or stale > 14 days as `At risk` rather than padding the weighted forecast.
- **Renewal & expansion QBRs (60 to 90 days before renewal)**: document realized results against original goals using real usage/ROI data, surface open friction honestly, and propose expansion only where usage proves clear value.

Done when every open opportunity has a buyer-verified stage, close date, dollar value, and dated next step.
