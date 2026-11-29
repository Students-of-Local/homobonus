---
name: management
description: >-
  Use when designing or running business management and operations: annual
  plans, quarterly OKRs, weekly KPI scorecards, operational review meetings,
  SOP writing, hiring role scorecards, structured interview rubrics, job offers
  and 30/60/90 onboarding, performance feedback, RACI ownership, vendor or
  project governance, or business risk registers and incident response, even if
  only a plan, rubric, or template is wanted.
---
# Management and Operations

Build repeatable operating systems that turn strategy into weekly execution without bureaucracy. Route employment-law questions (classification, offer clauses, termination rules) to `skills/business-law/SKILL.md` and `skills/state-law/SKILL.md`, and financial targets to `skills/business-finance/SKILL.md`.

## 1. Set the operating cadence and KPI scorecard

- **Annual plan (1 page)**: 3 to 5 company priorities, cash/revenue/margin targets from `skills/business-finance/SKILL.md`, hiring plan, and explicit non-goals.
- **Quarterly OKRs**: 2 to 4 Objectives per quarter, each with 2 to 4 numeric Key Results (baseline, target, owner, due date). Every KR measures an outcome, not an activity list.
- **Weekly KPI scorecard (5 to 12 leading + lagging metrics)**: every row carries `Metric`, `Owner`, `Target`, `Actual`, `Status (Green / Yellow / Red)`, and `1-Line Root Cause / Action` whenever Yellow or Red.
- **Structured weekly ops review (30 to 45 minutes)**:
  1. Scorecard exceptions only (skip Green metrics).
  2. Top 3 bottlenecks and owner commitments for the next 7 days.
  3. Cash / pipeline / fulfillment alerts.
  4. Decisions log (decision, owner, date, revisit date).

Done when every KPI has one named owner, a numeric target, and a weekly update source.

## 2. Write Standard Operating Procedures (SOPs)

Draft SOPs so a qualified newcomer can execute the workflow without guessing:

1. **Header**: Process name, single owner, trigger event, required tools/access, expected duration, and last-reviewed date.
2. **Preconditions**: exact inputs required before starting.
3. **Numbered steps**: one verb-led action per step, ending with a concrete check ("Confirm tracking number matches PO quantity" rather than "Verify shipment").
4. **Exceptions & escalation**: exact failure conditions and who handles them.
5. **Definition of done**: observable end state and where the completion artifact is logged.

Done when every step has a verifiable check and no step relies on tribal memory.

## 3. Hire, onboard, and manage performance

- **Role scorecard (before posting)**: mission in 1 sentence, 3 to 5 measurable 6-month and 12-month outcomes, must-have vs nice-to-have skills, compensation band, and reporting line.
- **Structured interview rubric**: write identical core questions and a 1-to-4 anchored scoring rubric before interviewing; include one practical work sample tied directly to real job output. Score independently before debriefing to cut halo bias.
- **Offer and 30/60/90 onboarding**: verify worker classification (W-2 vs 1099), state new-hire reporting, and mandatory labor notices via `skills/state-law/SKILL.md` before issuing an offer. Write Day 30 (learn systems + first small win), Day 60 (own core workflow with review), and Day 90 (independent KPI ownership) milestones.
- **Performance feedback (SBI + clear expectation)**: describe the exact `Situation`, observable `Behavior`, business `Impact`, and measurable target with a check-in date. For repeated underperformance, document facts objectively and consult employment counsel before issuing a formal PIP or termination in any state.
- **Hard stop**: never publish job postings, extend binding offers, run background checks, or send termination notices autonomously.

Done when the role scorecard, interview rubric, or 30/60/90 plan links directly to measurable outcomes and respects state labor boundaries.

## 4. Assign ownership (RACI) and govern projects

- Use a **RACI** table (`Responsible` does the work, `Accountable` has final sign-off, `Consulted` gives input before decision, `Informed` gets updates) for cross-functional projects and vendor deliveries.
- Enforce the **single-A rule**: every row has exactly one Accountable person. Two people accountable means nobody is accountable.
- Track project health weekly on Scope, Schedule, Budget, and Blockers; escalate any slip over 10% immediately with options (cut scope, add resource, move date).

Done when every deliverable has one Accountable owner, a target date, and a defined escalation trigger.

## 5. Maintain a risk register and incident response

- Build a 1-page **Risk Register** with columns: `Risk`, `Category (Cash / Legal / Supply / Key-Person / Cyber / Compliance)`, `Likelihood (1-5)`, `Impact (1-5)`, `Mitigation Owner`, `Preventive Action`, and `Contingency Plan`.
- For operational or security incidents, log: `Detected At`, `Severity`, `Customer/Financial Impact`, `Containment Action`, `Root Cause`, and `Preventive Fix (owner + due date)`. If customer personal data is exposed, immediately check state data-breach notification timelines in `skills/state-law/SKILL.md` and engage counsel.

Done when the top 5 business risks each have a preventive control and a named owner.
