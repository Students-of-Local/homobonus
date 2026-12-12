---
name: business-finance
description: >-
  Use when budgeting household income, comparing debt or savings plans,
  checking student aid, giving, personal taxes, matching owner draws, pricing services or products, building a quote, creating or chasing
  an invoice, setting up bookkeeping or a chart of accounts, reconciling bank
  statements, reading a P&L or balance sheet, building a 13-week cash-flow
  forecast, computing gross margin, break-even, CAC, LTV, payback, runway,
  landed cost, or reorder point, or planning quarterly estimated taxes, W-9s,
  1099-NECs, or a CPA handoff packet, even if only a rough number, formula, or
  template is wanted.
---
# Personal and business finance

Manage pricing, invoicing, bookkeeping, unit economics, cash flow, and business tax preparation with deterministic math. Run `skills/business-finance/scripts/biz_calc.py` for business calculations when Python is available, and read `skills/business-finance/references/financial-models.md` for chart-of-accounts, statement, and 13-week cash-flow templates. Route entity, contract, and state tax-registration questions to `skills/business-law/SKILL.md` and `skills/state-law/SKILL.md`. You are not a CPA.

## Start with one ledger

Use Python 3.11 or newer. From the plugin root, run `python3 skills/business-finance/scripts/finance.py` with the command below. Resolve the script to an absolute path if you change folders. Use redacted inputs. Never send records, move money or file returns.

- Personal only. Run `tools`, then `schema NAME`. Read the matching `REFERENCE.md` in the directory `erastus/finance/` next to the script in budgeting, debts, income, savings, aid or giving. Run `batch` with a JSON array on stdin. Each entry has `tool` and `args`. Supply all calls in order each time. Saving, loading and return preparation are disabled in batches. On error, fix the named call and rerun the whole array. Show every flag. A refusal or missing document stays unresolved.
- Business only. Use `business` followed by the existing calculator arguments.
- Both. Use `reconcile`. Copy one month of dollar amounts into plain JSON strings like "12.30" without currency symbols or commas for sales, business_costs, draw_paid, outside_income, home_costs, draw_received. Exclude the draw from income and expenses. Read the two draw entries separately. Ask for missing entries. Never assume a match or round away a difference. Report all three cash changes only on exit zero. This checks the supplied totals, not statement completeness.
- For returns, read `erastus/finance/taxes/REFERENCE.md` beside the script. Only a host with independent user-message capture can start intake. Without that, stop at a document checklist. For tax and benefit rules check the year, jurisdiction and primary source first. The personal return engine covers 2025 US federal, Pennsylvania and Erie local calculations. Stop outside documented coverage. Bring flags to a qualified preparer.

## Research and resume a cash mismatch

Use a private local job folder, one writer and two redacted exports. After an interruption, confirm no writer is active before removing an empty `.checking` directory. Start with `python3 skills/business-finance/scripts/research.py /absolute/job --month YYYY-MM`. Resume after each correction or compaction with the same absolute script and job paths, omitting `--month`. The first run asks for evidence.

1. Put one CSV per ledger in the job. Both start with `month,field,amount,reference`. Use the requested month, one plain dollar amount per field and a short, nonidentifying locator such as a page and row. In `business.csv` include sales, business_costs and draw_paid. In `home.csv` include outside_income, home_costs and draw_received.
2. Read the cited line for each total. Confirm the same period, currency, accounting basis and transfer on both sides. If a record disagrees, check the original entries for timing, missing lines or duplicates. Correct only from evidence. Never edit a value to force a match.
3. Rerun until the goal matches or the next correction requires a missing record. At a block, name the record and stop. If an accepted source changes, review the revision and start a separate job. Keep the previous one.
4. A match verifies arithmetic and source stability. Independently compare each total with its source before reporting. The checker cannot authenticate a record. For rates or filing rules, reopen primary sources for the correct year and jurisdiction and record the section and access date.

## 1. Price and quote

- Gather scope, estimated hours or unit COGS, target hourly rate or target gross margin, client budget, and pricing model (hourly, fixed fee, value-based, retainer, SaaS tier, or physical product). Ask for the target rate or margin; never invent one.
- **Services**: run `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py quote --hours <H> --rate <R> --mode <hourly|fixed> --buffer 1.2 --passthrough <P>`. Fixed-fee quotes default to a 1.2x scope-drift buffer unless the user specifies another buffer. Add pass-through costs at actual cost.
- **Physical goods**: compute full landed cost first via `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py landed-cost ...`, then verify gross margin and markup via `skills/business-finance/scripts/biz_calc.py margin`. Never confuse markup (profit / cost) with gross margin (profit / price).
- **Over-budget quote**: present the calculated price honestly, then offer reduced scope or phased milestones. Trade scope, never the base rate.
- **Payment structure**: require a deposit before work starts (commonly 30% to 50%), then tie every remaining payment to a verifiable deliverable milestone.

Done when every input, buffer, pass-through, payment milestone, and computed total is shown explicitly.

## 2. Invoice and accounts receivable

- Include: business legal name and address, client legal name, unique sequential invoice number, issue date, due date, itemized lines (quantity, unit price, line total), sales tax as a separate line only when applicable, total due, accepted payment methods, and late-fee terms only if stated in the signed contract.
- Use an EIN if the business has one or the client requires a tax ID. Never put a personal SSN on an invoice unless the owner explicitly decides to.
- **Sales tax verification**: before adding a sales tax line, verify through `skills/state-law/SKILL.md` whether (a) the business has physical or economic nexus and an active seller's permit in the buyer's delivery state/locality, (b) the specific product or service (tangible goods, digital goods, SaaS, services) is taxable there, and (c) the buyer provided a valid resale or exemption certificate (keep certificates on file by customer). Never charge sales tax without a permit, and never guess a local rate.
- **Collections cadence (draft only; owner sends)**: friendly reminder 3 days before due date -> overdue notice at +1 day -> phone/email check-in at +7 days -> formal past-due notice referencing contract late fee/work suspension at +15 days -> pause work per contract at +30 days.
- **Hard stop**: draft the invoice and reminder copy only; never send invoices, charge cards, or initiate ACH transfers.

Done when an outsider can reconcile every invoice line directly to the signed quote or SOW and sales-tax treatment is verified or explicitly marked for owner/CPA confirmation.

## 3. Bookkeeping, reconciliation, and cash flow

Use the standard structure in `skills/business-finance/references/financial-models.md`.

- Maintain one dedicated business bank account and one running ledger (date, counterparty, category, gross amount, processor fee, net deposit/withdrawal, receipt link). Keep receipts for every expense.
- **Cash vs Accrual**: cash basis records revenue when paid and expenses when disbursed (common for small service firms); accrual records revenue when earned and expenses when incurred (required for inventory-heavy firms, GAAP reporting, or larger businesses; confirm with a CPA).
- **Non-P&L items**: owner draws, owner contributions, loan principal repayments, personal estimated-tax payments, and internal bank transfers are balance-sheet items, **not** income or expenses. Give them dedicated non-P&L categories so P&L profit stays accurate while the ledger still reconciles to the bank statement.
- **Monthly close checklist**:
  1. Import all bank, credit card, and payment-processor transactions (record Stripe/PayPal gross sales and fees separately, not net deposits only).
  2. Match receipts to expenses and categorize every line.
  3. Reconcile ledger ending balance to the bank statement ending balance to the penny.
  4. Review aged Accounts Receivable (AR) and Accounts Payable (AP).
  5. Update the **13-week rolling cash-flow forecast** (beginning cash + expected collections by week minus committed payroll, rent, inventory, taxes, and vendor bills) and check minimum cash balance.

Done when ending ledger balance equals bank statement balance, non-P&L transfers are separated from P&L, and the 13-week low-cash week is identified.

## 4. Unit economics, break-even, and runway

Compute every metric deterministically with `skills/business-finance/scripts/biz_calc.py` (use `--json` when feeding reports or decks):

- **Gross margin & markup**: `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py margin --price <P> --cost <C>`
- **Break-even**: `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py breakeven --fixed-costs <F> --price <P> --variable-cost <V>`
- **Burn & runway**: `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py runway --cash <CASH> --monthly-revenue <REV> --monthly-expenses <EXP>`
- **SaaS / customer unit economics**: `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py unit-econ --arpa <ARPA> --gross-margin <GM> --monthly-churn <CHURN> --cac <CAC>` (outputs LTV, LTV:CAC ratio, and CAC payback months)
- **Inventory landed cost & reorder point**: `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py landed-cost ...` and `python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py reorder ...`
- Always add a 3-case sensitivity table (downside, base, upside) varying the two biggest drivers (price/volume or churn/CAC) so decisions do not hinge on a single point estimate.

Done when every ratio cites its exact formula, time period, and denominator, with zero hand-waved estimates.

## 5. Business tax preparation and CPA handoff

- **Estimated tax reserve (nationwide, all US states)**: set aside a share of every net payment in a dedicated tax savings account.
  - *Prior-year ratio method* (only when last year had positive net profit and this year is comparable): `(federal + state + local tax attributable strictly to the business) / prior-year business net profit`. Exclude spouse wages and non-business income; ask for the exact figures rather than guessing.
  - *First-year or non-comparable year method*: reopen current-year federal tax brackets and self-employment tax rules at `https://www.irs.gov/` and the business's state/local revenue portal (`skills/state-law/SKILL.md`), record the read dates, calculate from live rates, and label the result `Estimate`.
- **Federal safe harbor**: paying 100% of prior-year total federal tax (110% if prior-year AGI exceeded $150,000, or $75,000 married filing separately) or 90% of current-year tax generally avoids federal underpayment penalties (`Settled` federal framework; confirm current Form 1040-ES / 1120-W dates on `irs.gov` and check state estimated-tax safe harbors separately).
- **Contractors & 1099-NEC**: collect a signed **Form W-9** before issuing the first payment to any US non-corporate service vendor. Track cumulative calendar-year payments per vendor (excluding payments made by credit card or third-party payment networks reported on Form 1099-K) and check the live IRS reporting threshold and January filing deadline on `irs.gov` before year-end.
- **Payroll taxes**: if paying W-2 wages (including S-Corp owner salary), verify federal Form 941/940 deposits plus state withholding and SUTA filings (`skills/state-law/SKILL.md`).
- **CPA handoff packet**: reconciled P&L, Balance Sheet, year-end bank and credit card statements, fixed-asset purchases over capitalization threshold, mileage/home-office logs, W-9 folder, 1099 summary, prior-year return, and state nexus/sales-tax summary.
- **Hard stop**: stop at `Calculate estimate and confirm final payment amounts and elections with a CPA or official IRS/state instructions.` Never file returns or schedule tax payments.
