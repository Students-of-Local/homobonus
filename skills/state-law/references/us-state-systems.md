# US State Business Systems Reference (50 States + DC)

Use this reference to locate official `.gov` portals fast and avoid common multi-state traps. **Always reopen the official state `.gov` page and record the read date before relying on any tax rate, filing fee, nexus threshold, or deadline.** State legislatures update thresholds, fees, and privacy statutes every session.

## 1. How to verify an official state portal (avoid filing mills)

Search engines regularly display paid third-party filing services above state agencies. Apply these checks before trusting any link:

1. **Check the domain suffix**: prefer `.gov`, `.us` (for example `state.<xx>.us`), or an official state domain linked directly from `https://www.usa.gov/state-governments`.
2. **Verify agency naming differences**:
   - Most states file entities with the **Secretary of State (SOS)**.
   - Notable exceptions: **Arizona** (Arizona Corporation Commission for corporations/LLCs), **Delaware** (Division of Corporations, `corp.delaware.gov`), **District of Columbia** (Department of Licensing and Consumer Protection, DLCP), **Florida** (Division of Corporations, `sunbiz.org`, officially run by the Florida Department of State), **Maryland** (State Department of Assessments and Taxation, SDAT), **Massachusetts** (Secretary of the Commonwealth), **Michigan** (Department of Licensing and Regulatory Affairs, LARA), **New Jersey** (Division of Revenue and Enterprise Services, DORES), **New York** (Department of State), **Pennsylvania** (Department of State), **Utah** (Division of Corporations and Commercial Code), **Virginia** (State Corporation Commission, SCC), **Wisconsin** (Department of Financial Institutions, DFI).
3. **Verify official tax agency naming**: commonly called Department of Revenue (DOR), Department of Taxation, Comptroller (MD, TX), Franchise Tax Board + CDTFA + EDD (CA splits income, sales, and payroll across three separate agencies), Department of Taxation and Finance (NY), or Revenue Administration Division.
4. **Cross-check via federal directories**:
   - All 50 state government homepages: `https://www.usa.gov/state-governments`
   - State tax agencies directory (FTA): `https://taxadmin.org/state-tax-agencies/`
   - State labor offices (US DOL): `https://www.dol.gov/agencies/whd/state/contacts`
   - State workers' compensation officials (US DOL): `https://www.dol.gov/agencies/owcp/wc`
   - State Attorneys General (NAAG): `https://www.naag.org/find-my-ag/`

## 2. Quick-lookup query templates for any state

Replace `<State>` and `<City/County>` when searching live sources:

- Entity & filings: `site:.gov "<State>" business entity search OR articles of organization`
- Sales & business tax: `site:.gov "<State>" department of revenue sales tax permit economic nexus`
- Payroll & labor: `site:.gov "<State>" unemployment tax employer registration workers compensation`
- Local permits: `site:.gov "<City>" "<State>" business license zoning home occupation`
- Primary statutes: `site:.gov "<State>" legislature revised statutes OR general statutes`
- Consumer / privacy: `site:.gov "<State>" attorney general consumer protection data privacy`

## 3. Structural differences across US states (verify live before acting)

These structural categories help you ask the right questions quickly. Verify exact current rates, exemptions, and thresholds on the state's `.gov` site.

### A. States without a general statewide sales tax
- **Delaware, Montana, New Hampshire, Oregon**: no general statewide sales tax.
- **Alaska**: no statewide sales tax, **but** many boroughs and municipalities levy local sales taxes (check the Alaska Remote Seller Sales Tax Commission for remote sellers).
- **Trap**: "No sales tax" does not mean "no business tax." Delaware levies a business gross receipts tax; Oregon levies a Corporate Activity Tax above its threshold; New Hampshire levies Business Profits Tax and Business Enterprise Tax.

### B. States with notable home-rule local sales tax complexity
- **Colorado, Louisiana, Alabama, Alaska** (and to a lesser extent **Arizona** Transaction Privilege Tax and **Illinois**): local jurisdictions may administer separate local rates, rules, or filings beyond the state return. Check whether the state has a unified local filing portal (such as Colorado's SUTS system) before assuming one state return covers every city.

### C. States without a broad personal income tax on wages (check business-level taxes separately)
- **Alaska, Florida, Nevada, New Hampshire, South Dakota, Tennessee, Texas, Washington, Wyoming**.
- **Trap**: Pass-through owners in these states may still face state-level entity taxes (for example TX franchise tax, TN franchise and excise tax, WA B&O and capital gains tax, NV Commerce Tax, NH business taxes, or FL corporate income tax for C-Corps).

### D. Gross receipts, franchise, and minimum annual entity taxes
Check these explicitly even when a business has low or zero net profit:
- **California**: annual LLC franchise tax (minimum $800 historically, plus gross receipts LLC fee tiers; verify current exemption rules for first-year filings on `ftb.ca.gov`).
- **Delaware**: annual franchise tax (corporations, with Assumed Par Value vs Authorized Shares calculation) or flat annual LLC tax, plus gross receipts tax for in-state activity.
- **Nevada**: annual State Business License fee + Commerce Tax (above gross revenue threshold).
- **Ohio**: Commercial Activity Tax (CAT; check current exclusion threshold on `tax.ohio.gov`).
- **Oregon**: Corporate Activity Tax (CAT) on Oregon commercial activity above statutory threshold.
- **Texas**: Franchise (margin) tax; verify current no-tax-due revenue threshold and Public Information Report filing rule on `comptroller.texas.gov`.
- **Washington**: Business & Occupation (B&O) tax levied on gross receipts across service/retail/wholesale classifications, with small business credits.

### E. Home-state vs Delaware / Wyoming formation trade-off
- **Operating physically in one state**: forming an LLC in your home state is usually simpler and cheaper. Forming in Delaware or Wyoming while running the business from another state typically requires **foreign qualification** in your home state, meaning two sets of registered agent fees, two annual reports, and home-state tax compliance anyway.
- **When Delaware C-Corp makes sense**: venture-backed startups planning institutional equity financing (investors expect Delaware corporate law and Court of Chancery precedent).
- **Always compare**: total 3-year cost of home-state formation vs out-of-state formation + home-state foreign qualification + registered agent + franchise taxes.

### F. Multistate triggers that sneak up on small businesses
1. **Remote employees**: hiring a single W-2 employee in another state typically creates **physical nexus** there, triggering foreign qualification review, SUTA registration, state income tax withholding, workers' comp, state labor law compliance, and potentially sales tax and corporate income tax nexus.
2. **Third-party warehouse inventory**: storing goods in a third-party logistics (3PL) or marketplace warehouse (such as Amazon FBA) in another state can create physical sales and income tax nexus.
3. **Post-*Wayfair* economic nexus**: crossing a state's dollar sales threshold (commonly $100,000, sometimes $250,000 or $500,000; check whether a 200-transaction test still exists) creates a sales tax collection obligation even with zero physical presence.
4. **Streamlined Sales Tax (SST)**: 24 member states participate in the Streamlined Sales Tax Governing Board (`https://www.streamlinedsalestax.org/`), offering uniform definitions and a centralized registration option for remote sellers.
5. **Independent contractor classification**: strict **ABC test** states (such as California, Massachusetts, and New Jersey) presume a worker is an employee unless the business proves all three prongs (free from control, work outside the usual course of business, independently established trade). Do not reuse a generic contractor template across states without checking the worker's state test.

### G. Monopolistic workers' compensation states
In **North Dakota, Ohio, Washington, and Wyoming**, employers generally must purchase workers' compensation coverage through the state-run fund rather than a private insurance carrier (verify current rules and self-insurance exceptions on the state's official workers' comp portal).

## 4. State-by-state portal pattern summary

Every US state + DC follows the 6-portal structure in `SKILL.md`. When mapping a specific state, build a 6-row table covering:
1. Entity registry (SOS / Corporation Commission / Division of Corporations)
2. Revenue / Taxation (Sales, Use, Income, Franchise, Gross Receipts)
3. Labor / Workforce (SUTA, Withholding, Workers' Comp, Wage & Hour)
4. Licensing & Municipal (State general license if any, occupational board, city/county zoning & business tax)
5. Primary Legislature Statute & Administrative Code
6. Attorney General (Consumer Protection, Auto-Renewal, Data Privacy, Breach Notice)
