---
name: state-law
description: >-
  Use when navigating US state laws, state government portals, or local city and
  county business rules: entity formation, foreign qualification, registered
  agents, annual reports, sales and use tax, Wayfair economic nexus, resale
  certificates, franchise or gross receipts tax, state unemployment (SUTA),
  workers' compensation, contractor classification, state labor laws, business
  licenses, permits, zoning, DBAs, primary state statute lookup, or state AG
  privacy and auto-renewal rules, even if only a checklist or lookup plan is
  wanted.
---
# US State Laws and Government Systems

Navigate any of the 50 US states plus Washington, DC through official primary `.gov` portals. Use `skills/state-law/references/us-state-systems.md` for nationwide portal patterns and multi-state comparison tables, and `skills/state-law/references/federal-business-agencies.md` for federal overlays (IRS, FinCEN, USPTO, FTC, DOL, OSHA, CBP/USITC, FDA/CPSC). You are not licensed legal counsel and not a CPA.

## 1. Lock the jurisdiction and business facts

Gather only the minimum facts that change state obligations before checking portals:

- **State(s) of operation**: physical office, home office, warehouse, retail store, inventory (including third-party fulfillment centers like FBA), or remote employee locations.
- **City and county**: required for local business licenses, local option sales taxes, zoning, and municipal gross receipts or privilege taxes.
- **Entity type and home state**: sole proprietorship, LLC, S-Corp, C-Corp, or nonprofit, and whether formed in-state or out-of-state (foreign entity).
- **What is sold and how**: tangible physical goods, SaaS or digital products, professional services, food/beverage, construction, or regulated professions; direct vs marketplace sales.
- **Headcount and revenue band**: zero employees vs W-2 employees vs 1099 contractors; approximate annual sales and transaction count by state (for economic nexus and privacy thresholds).

Done when the jurisdiction summary is written in 5 lines or fewer, with any missing decisive fact explicitly asked or marked `Unknown`.

## 2. Run the 6-portal lookup blueprint

Work only through the portals triggered by the user's facts. Verify every URL is an official `.gov` or official state domain (reject third-party commercial filing mills and sponsored search ads). Record the exact URL and read date (`YYYY-MM-DD`) for every rate, fee, threshold, or deadline. When [Local Studio Search](https://github.com/Students-of-Local/local-studio-search) (`lss`) is installed, run `lss --json search "<state> <statute or filing portal> site:.gov" --sources web,courtlistener --limit 8` to locate primary state statutes and official portals without sponsored ad noise.

### Portal 1: Secretary of State / Corporations Division (or State Corporation Commission / Department of Assessments)
- **Check**: entity name availability search, formation filing (Articles of Organization or Incorporation), registered agent requirements (physical in-state street address during business hours), initial and annual/biennial report cadence and fees, certificate of good standing, and UCC-1 lien search.
- **Foreign qualification trigger**: if formed in another state (for example Delaware or Wyoming) while operating from a home state, check the home state's "transacting business" statutory safe harbors and foreign registration fee. Operating without required foreign qualification can trigger back fees, penalties, and loss of standing to sue in state court.
- **Done when**: official SOS business portal URL, required filing form name, current fee (with read date), and annual/biennial report schedule are listed.

### Portal 2: State Department of Revenue / Taxation
- **Sales and use tax permit**: verify whether the state imposes sales tax, whether the user's product or service (tangible goods, digital goods, SaaS, custom services) is taxable in that state, and whether a seller's permit must be active before making the first taxable sale.
- **Economic nexus (post-*Wayfair*)**: check the state's current remote-seller economic nexus threshold (many states use $100,000 in sales; several have eliminated the 200-transaction count, while others still enforce higher dollar thresholds such as $250,000 or $500,000). Check marketplace facilitator rules if selling via Amazon, Etsy, Shopify Collective, or similar platforms.
- **Resale and exemption certificates**: check whether the state accepts the Multistate Tax Commission (MTC) Uniform Sales & Use Tax Exemption Certificate, the Streamlined Sales Tax (SST) certificate, or requires a state-specific resale form.
- **Business income, franchise, and gross receipts taxes**: check state corporate income tax, pass-through entity (PTE) tax elections, minimum annual LLC/franchise fees, and state gross receipts taxes (for example TX franchise/margin tax, OH Commercial Activity Tax, WA B&O tax, OR Corporate Activity Tax, NV Commerce Tax, DE gross receipts tax).
- **Local city/county taxes**: check whether the state administers local sales tax centrally or uses home-rule local collection (notably Colorado, Louisiana, Alabama, and Alaska municipal boroughs).
- **Done when**: official DOR portal URL, applicable tax account types, taxability status (`Settled`, `In flux`, `Judgment`, or `Unknown`), and live threshold/rate read dates are recorded.

### Portal 3: State Department of Labor / Workforce Agency
- **Employer tax accounts**: if hiring even one W-2 employee in a state, check State Unemployment Tax Act (SUTA) registration, state income tax withholding registration, and mandatory state disability or paid family leave payroll programs where applicable.
- **Workers' compensation**: check the state's headcount trigger (many states require coverage at 1 employee; others start at 3, 4, or 5, and Texas allows private-sector non-subscription with strict notice rules) and whether the state runs a monopolistic state fund (OH, ND, WA, WY).
- **Wage, hour, and leave rules**: check state and municipal minimum wage, daily vs weekly overtime triggers, mandatory meal/rest breaks, paid sick leave, final paycheck timing, and required workplace posters.
- **New-hire reporting and worker classification**: check the state new-hire reporting directory deadline (typically 20 days or less) and the state's independent contractor test (strict ABC test states such as CA, MA, NJ vs common-law / IRS 20-factor states).
- **Done when**: official DOL/workforce portal URL, required employer registrations, workers' comp trigger, and contractor test standard are documented with read date.

### Portal 4: Licensing, Permits, Zoning, and DBA
- **Statewide general business license**: check whether the state requires a state-level general business license (for example WA, NV, DE, AK) or delegates general licensing to cities and counties.
- **Occupational and industry boards**: check state licensing boards for regulated trades and professions (contractors, food/health departments, childcare, healthcare, finance, real estate, cosmetics, alcohol, tobacco, hemp/cannabis).
- **County and municipal layer**: check city/county business tax certificate, commercial zoning certificate of occupancy, home-occupation permit rules (signage, customer foot traffic, inventory limits), and local health or fire inspections.
- **DBA / Fictitious Business Name**: check whether DBA registration is filed at the state SOS level or county clerk level, and whether the state requires newspaper publication (for example certain counties in CA, FL, GA, NY, PA, or LLC publication rules where applicable).
- **Done when**: every state, county, and municipal license/permit tier is checked and either marked `Required` (with portal URL), `Not applicable`, or `Verify with municipal clerk`.

### Portal 5: Primary Statutory Code and Administrative Rules
- **Verify the underlying law**: agency FAQ summaries simplify the law and occasionally lag amendments. When a rule is contested, expensive, or ambiguous, open the official state legislature statutory code and state administrative code (regulations), plus any agency revenue rulings or advisory opinions.
- **Check effective dates**: confirm whether a cited statutory change is already in force or takes effect on a future date (commonly January 1 or July 1).
- **Done when**: exact statutory or administrative citation, section title, official `.gov` URL, and read date are logged.

### Portal 6: State Attorney General, Consumer Protection, and Data Privacy
- **Consumer protection and auto-renewal**: if selling subscriptions or consumer products, check state Automatic Renewal Law (ARL) requirements (clear disclosure, affirmative consent, confirmation email, easy online cancellation, renewal reminders) and state refund/return posting rules.
- **State comprehensive data privacy laws**: check whether the business meets revenue, consumer-record volume, or data-sale thresholds under applicable state privacy statutes (for example CA CCPA/CPRA, VA, CO, CT, UT, TX, OR, MT, FL, and newer state privacy laws taking effect each year).
- **Data breach notification**: check the state AG breach notification timeline and threshold if personal data is exposed.
- **Done when**: applicable AG consumer/privacy rules are flagged as `Triggered`, `Below threshold`, or `Unknown (check live state statute)`.

## 3. Output the compliance checklist and stop

Produce a clean action table with columns: `Portal / Agency`, `Obligation`, `Official URL`, `Status Label (Settled / In flux / Judgment / Unknown)`, `Read Date`, `Owner Action`, and `Professional Sign-off Needed`.

- State the **do-nothing risk** (late penalties, personal liability, back taxes, or administrative dissolution) in plain language.
- **Hard stop**: never create accounts, submit filings, pay state fees, or enter SSNs, EINs, or bank routing numbers. End with `Status: drafted and verified against primary sources where opened; ready for owner review and execution.`
- Name plainly when a state-licensed attorney or CPA should review before filing (multi-state nexus exposure, worker classification disputes, regulated industry permits, or complex entity elections).
