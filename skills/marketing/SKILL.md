---
name: marketing
description: >-
  Use when defining an ideal customer profile (ICP) or positioning, writing a
  competitor matrix, selecting marketing channels (SEO, content, email, social,
  partnerships, paid ads), auditing a landing page or web copy, writing a
  campaign brief, analyzing funnel or cohort metrics, designing an A/B test, or
  checking FTC advertising and endorsement compliance, even if only a plan,
  audit, or rough copy draft is wanted.
---
# Marketing and Positioning

Build honest, measurable demand generation anchored in real customer problems and verified unit economics. Pull allowable CAC and margin ceilings from `skills/business-finance/SKILL.md`, and check state/federal marketing rules via `skills/state-law/SKILL.md` and `skills/state-law/references/federal-business-agencies.md`.

## 1. Define ICP and sharp positioning

Never start with ad creative or channels before the buyer and differentiation are sharp:

- **Ideal Customer Profile (ICP)**: firmographics/demographics, triggering event ("why buy now?"), budget holder vs day-to-day user, and disqualifiers (who is a bad fit).
- **Jobs-to-Be-Done & proof**: write the buyer's exact painful current alternative, the specific switch outcome, and the verifiable evidence you actually hold (product demo, benchmark, real customer quote with permission, warranty). Never invent case studies, logos, review counts, or performance claims.
- **Honest competitor matrix**: compare 3 to 5 real alternatives (including "do nothing / spreadsheets") on price, setup time, core strength, and where each rival genuinely wins. Credibility comes from naming where competitors fit better and why your wedge beats them for your ICP.

Done when the positioning statement names target buyer, painful status quo, specific differentiation, and real proof in under 60 words.

## 2. Select channels with CAC guardrails

Before recommending paid or organic channels, get gross margin, average order value or ARPA, and target payback period from `skills/business-finance/SKILL.md` (`biz_calc.py unit-econ` or `margin`):

- Pick **1 primary channel and 1 secondary channel** matched to buyer behavior and budget (do not spread a small team across 6 channels):
  - *High-intent search (SEO / Search Ads)*: best when buyers actively search for the solution.
  - *Targeted outbound / partnerships / local referrals*: best for high-ACV B2B or local services.
  - *Organic content / email lifecycle*: best for trust-building, repeat purchase, and educating buyers over a multi-week decision cycle.
  - *Paid social / display*: only after offer conversion is proven on a landing page and unit economics support test spend.
- Set explicit **kill criteria** before launching any paid test (maximum test spend, minimum conversion rate, maximum allowable CAC, and test end date).

Done when each chosen channel has a target audience, offer, budget cap, allowable CAC, and stop/scale rule.

## 3. Audit landing pages and draft human copy

Apply these checks to any landing page, product page, or email sequence:

1. **Five-second clarity**: headline states what the product is, who it is for, and the concrete outcome in plain words. Cut buzzwords, filler openers, and vague superlatives.
2. **One primary call to action**: match CTA friction to buyer intent ("Book a 15-minute scope call" or "Download spec sheet" rather than five competing buttons).
3. **Answer the real objections**: pricing/range, implementation time, compatibility, return/cancellation policy, and what happens after clicking.
4. **Proof over adjectives**: replace "industry-leading" or "seamless" with verifiable facts (turnaround days, dimensions, exact inclusions, real warranty terms).
5. **FTC & compliance check**:
   - All material performance, savings, or "Made in USA" claims must be substantiated before publishing.
   - Disclose affiliate links, paid sponsorships, and incentivized reviews clearly and conspicuously.
   - Email campaigns must comply with CAN-SPAM (accurate header/subject, physical postal address, working one-click unsubscribe honored promptly).
   - Subscription/free-trial checkout pages must disclose recurring price, billing cadence, and cancellation method clearly (check state Automatic Renewal Laws via `skills/state-law/SKILL.md`).

Done when every claim in the copy ties to a real fact, objections are answered above the fold or in FAQ, and FTC/CAN-SPAM checks pass.

## 4. Write campaign briefs, measure funnels, and run A/B tests

- **1-page Campaign Brief**: Goal (numeric), Audience, Offer, Channels, Creative/Copy Assets, Tracking (UTM naming convention + conversion event), Budget Cap, Dates, and Owner.
- **Funnel & cohort review**: report exact counts and conversion rates at every stage (`Impressions -> Clicks -> Qualified Leads -> Opportunities -> Closed Won -> Retained at Day 90`) with exact denominators and date ranges. Separate blended CAC from paid CAC.
- **A/B testing discipline**: test one primary hypothesis at a time (headline, offer, pricing page layout), declare the primary metric and minimum sample size before starting, and do not call a winner on tiny noisy samples.
- **Hard stop**: draft copy, briefs, and ad setups only; never publish pages, launch paid ad spend, or send mass emails autonomously.

Done when the brief or audit includes exact metrics, denominators, compliance checks, and `Status: drafted; ready for owner review before publishing or spending.`
