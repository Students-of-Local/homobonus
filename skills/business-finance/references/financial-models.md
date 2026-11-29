# Financial Models, Chart of Accounts, and Cash-Flow Reference

Use these templates when setting up books, preparing monthly reports, or building a 13-week rolling cash-flow forecast.

## 1. Starter Chart of Accounts (Small Business)

Keep categories lean so every transaction has one obvious home.

### Income (4000s)
- `4010` Product Sales / Merchandise Revenue
- `4020` Service / Consulting Revenue
- `4030` Subscription / Recurring Revenue
- `4090` Discounts, Refunds, and Returns (contra-revenue)

### Cost of Goods Sold (5000s)
- `5010` Inventory / Raw Materials / Manufacturing
- `5020` Inbound Freight, Customs Duties, and Packaging
- `5030` Direct Contractor Labor (project-tied)
- `5040` Payment Processing Fees (Stripe, PayPal, merchant fees)
- `5050` Direct Hosting / Third-Party API Usage (for SaaS)

### Operating Expenses (6000s)
- `6010` Payroll, Wages, and Employer Payroll Taxes
- `6020` Rent, Utilities, and Facilities
- `6030` Software and Subscriptions
- `6040` Marketing and Advertising
- `6050` Professional Services (Legal, CPA, Bookkeeping)
- `6060` Business Insurance (GL, E&O, Cyber, Workers' Comp)
- `6070` Office Supplies and Small Equipment
- `6080` Travel and Business Meals (track meals separately for tax deductibility rules)
- `6090` Licenses, Permits, and State Annual Reports
- `6100` Bank Fees and Interest Expense

### Balance Sheet & Non-P&L Accounts (1000s to 3000s, excluded from P&L)
- `1010` Business Checking Account
- `1020` Business Tax Reserve Savings Account
- `1100` Accounts Receivable (unpaid customer invoices)
- `1200` Inventory on Hand
- `1500` Fixed Assets (equipment, machinery, tooling)
- `2010` Accounts Payable (unpaid vendor bills)
- `2020` Business Credit Card Payable
- `2100` Sales Tax Payable (trust fund money; never treat collected sales tax as revenue)
- `2200` Payroll Liabilities Payable
- `2500` Loans and Notes Payable (principal only; interest goes to `6100`)
- `3010` Owner Contributions / Paid-In Capital
- `3020` Owner Draws / Distributions (non-P&L)
- `3030` Personal Estimated Tax Transfers (non-P&L)

## 2. Three Financial Statements (How They Connect)

1. **Profit & Loss (Income Statement)**: `Revenue - COGS = Gross Profit`; `Gross Profit - Operating Expenses = Operating Income (EBITDA/EBIT)`; `Operating Income - Interest & Entity Taxes = Net Income`. Shows profitability over a period (month, quarter, year).
2. **Balance Sheet**: `Assets = Liabilities + Equity` at a single point in time. Catches cash trapped in inventory, unpaid AR, sales tax owed, and debt balances that the P&L hides.
3. **Statement of Cash Flows**: reconciles Net Income to actual cash change across Operating, Investing (equipment/tooling), and Financing (loans, owner contributions/draws) activities. A profitable business can still run out of cash if AR or inventory grows faster than collections.

## 3. 13-Week Rolling Cash-Flow Forecast Template

Update every Monday morning. Use actual invoice due dates and known payment lags, not optimistic wish dates.

| Line Item | Week 1 | Week 2 | Week 3 | ... | Week 13 |
| --- | --- | --- | --- | --- | --- |
| **Beginning Cash** | | | | | |
| (+) Customer Collections (AR + Cash Sales) | | | | | |
| (+) Deposits on Signed Deals | | | | | |
| **Total Cash In** | | | | | |
| (-) Payroll & Employer Taxes | | | | | |
| (-) Inventory / Supplier Deposits & Balances | | | | | |
| (-) Rent, Utilities, Software, Insurance | | | | | |
| (-) Marketing & Contractors | | | | | |
| (-) Sales Tax & Estimated Tax Remittances | | | | | |
| (-) Debt Service / Owner Draws | | | | | |
| **Total Cash Out** | | | | | |
| **Net Cash Flow (In - Out)** | | | | | |
| **Ending Cash** | | | | | |
| *Minimum Safety Buffer Target* | | | | | |
| *Surplus / (Shortfall) vs Buffer* | | | | | |

**Action trigger**: whenever Ending Cash drops below the safety buffer in any future week, act immediately (accelerate AR collections, negotiate supplier terms, cut discretionary spend, or pause non-essential hires) before the shortfall arrives.

## 4. Key Formulas Quick Reference

- `Gross Margin (%) = (Price - Unit Cost) / Price`
- `Markup (%) = (Price - Unit Cost) / Unit Cost`
- `Contribution Margin per Unit = Price - Variable Cost per Unit`
- `Break-Even Units = Fixed Costs / Contribution Margin per Unit`
- `Net Monthly Burn = Monthly Expenses - Monthly Revenue` (when Expenses > Revenue)
- `Runway (months) = Cash on Hand / Net Monthly Burn`
- `LTV (subscription) = (ARPA * Gross Margin) / Monthly Churn Rate`
- `CAC Payback (months) = CAC / (ARPA * Gross Margin)`
- `Reorder Point (units) = (Average Daily Sales * Lead Time Days) + Safety Stock`
