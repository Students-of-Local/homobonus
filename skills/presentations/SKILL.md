---
name: presentations
description: >-
  Use when building, structuring, or reviewing a business presentation or slide
  deck: investor pitch deck, board or investor update, client sales deck or
  proposal deck, Quarterly Business Review (QBR), or executive strategy and
  operations review, including HTML slide templates and print-to-PDF export,
  even if only a slide outline, narrative review, or speaker notes are wanted.
---
# Business Presentations and Executive Decks

Build crisp, decision-ready slide decks using the Pyramid Principle, real denominators, and clean 16:9 HTML/PDF output. Pull financial tables and unit economics from `skills/business-finance/SKILL.md` (`biz_calc.py --json`), operational KPIs from `skills/management/SKILL.md`, and commercial scope from `skills/sales/SKILL.md`.

## 1. Pick the deck type and outline the narrative first

Write the **action-title outline** (every slide title states the takeaway, not a topic label) before laying out any visual. Example: `"Gross margin rose 4.2 pts in Q3 after renegotiating FOB freight"` instead of `"Q3 Financials"`.

### Standard structures by deck type
- **Investor Pitch Deck (10 to 13 slides + Appendix)**:
  1. Cover (company, 1-line category, date, presenter)
  2. Problem (specific buyer pain + verifiable cost of status quo)
  3. Solution & Product (real screenshot/demo workflow, no mock vaporware)
  4. Traction & Proof (real revenue, active customers, and retention with exact dates and denominators)
  5. Market Size (strictly **bottom-up** TAM/SAM/SOM: `# target buyers x verified ACV`, never top-down "1% of a $100B market")
  6. Business Model & Unit Economics (pricing, gross margin, CAC, LTV, payback from `biz_calc.py`)
  7. Go-to-Market (proven channels, sales cycle, conversion rates)
  8. Competitive Landscape (honest matrix naming where rivals win and your exact wedge)
  9. Team (relevant domain execution)
  10. Financial Summary & Use of Funds (12 to 24 month milestones, burn, runway)
  11. The Ask (exact amount, instrument, milestone unlocked)
  12. Appendix (detailed P&L, cohorts, pipeline, legal/IP status)
- **Board / Investor Update (6 to 9 slides)**: Executive Verdict (Red/Yellow/Green) -> KPI Scorecard vs Plan -> Cash, Burn & Runway -> Wins & Misses (root causes) -> Key Strategic Decisions Needed -> Next Quarter Priorities -> Appendix.
- **Client Sales / Proposal Deck (6 to 10 slides)**: Buyer's Situation & Cost of Inaction -> Proposed Approach -> Scope & Deliverables -> Relevant Real Proof -> Timeline & Milestones -> Investment Options (computed via `biz_calc.py quote`) -> Next Step & Date.
- **Quarterly Business Review / QBR (6 to 8 slides)**: Period Scorecard vs Goals -> Realized Value & Usage Data -> Open Issues & Fixes -> Next Quarter Roadmap -> Expansion or Renewal Options.
- **Operational / Strategy Review (5 to 8 slides)**: Decision Requested Up Front -> Current Baseline & Bottleneck -> Options Compared (cost, risk, timeline) -> Recommended Plan & RACI -> Risk Mitigation.

Done when every slide has an action title and the titles read alone tell the complete argument from start to finish.

## 2. Enforce slide density, honesty, and visual clarity

- **One idea and one primary visual or table per slide**: cap body copy at 3 to 5 short bullets (under 15 words per bullet) or one structured table/chart. Move dense backup data to the **Appendix**.
- **Real denominators and dates on every metric**: write `"$142k MRR (+18% QoQ, n=64 active accounts, as of 2026-09-30)"`, never `"Strong growth"`. Never invent logos, testimonials, market sizes, or forecasts without clearly labeling `Projected` vs `Actual`.
- **Speaker notes**: give each slide 2 to 4 brief spoken talking points (what to say out loud without reading the slide verbatim).
- **Grayscale-safe contrast**: design so every table, callout, and status badge stays legible when printed in black and white (pair color with explicit text labels like `ON TRACK`, `AT RISK`, `OFF TRACK`).

Done when no slide exceeds one primary visual/table plus concise takeaways, and every number carries its period and source.

## 3. Build the HTML deck and export PDF

1. Copy `skills/presentations/templates/business-deck.html` as the starting point for self-contained 16:9 decks. Keep CSS clean, legible, and print-ready (`@page { size: 1280px 720px; margin: 0; }`).
2. Render to PDF when requested using `skills/presentations/scripts/make_pdf.py`:

```bash
python3 <homobonus-dir>/skills/presentations/scripts/make_pdf.py path/to/deck.html path/to/deck.pdf
```

3. **Verify before reporting done**:
   - Inspect slides at desktop `1280x720` (confirm zero clipped text, zero overflowing tables, clean margins, slide numbers aligned) and mobile `390x844` (confirm responsive reading view stacks cleanly without horizontal scroll).
   - Check the exported PDF page count matches the exact slide count (one slide per page, zero blank trailing pages).
   - If you cannot open a browser or render screenshots in the current environment, state `drafted (unrendered visually)` and give the owner the exact verification steps.

Done when the deck narrative, math, responsive HTML layout, and PDF page count are verified (or explicitly reported as unrendered draft).
