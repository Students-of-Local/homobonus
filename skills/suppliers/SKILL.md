---
name: suppliers
description: >-
  Use when sourcing domestic or international suppliers, manufacturers,
  co-packers, or wholesalers, vetting a factory or vendor, drafting an RFQ or
  RFP, comparing supplier quotes on landed cost, checking Incoterms (EXW, FOB,
  CIF, DDP), HS codes, USITC tariffs, MOQs, payment terms, golden samples, AQL
  pre-shipment inspection, defect remedies, IP or mold ownership, or safety
  stock and reorder points, even if only a checklist, RFQ template, or cost
  comparison is wanted.
---
# Suppliers and Procurement

Find, vet, compare, and manage physical-goods manufacturers, wholesalers, and key vendors with apples-to-apples landed cost math and tight quality controls. Use `skills/suppliers/references/supplier-rfq-template.md` for structured RFQs, compute all unit costs and reorder points via `skills/business-finance/scripts/biz_calc.py`, check import/product agencies in `skills/state-law/references/federal-business-agencies.md`, and review supply contracts via `skills/business-law/SKILL.md`.

## 1. Define product spec and sourcing route

Clarify before contacting any vendor:

- **Exact product specification**: dimensions, materials, tolerances, weight, packaging, labeling/barcodes (UPC/GS1), and regulatory standards (FDA, CPSC/CPC, FCC, UL/ETL, Prop 65 where applicable).
- **Supplier type**: direct contract manufacturer/OEM (custom specs, tooling, lower unit cost, higher MOQ), white-label/ODM factory (existing mold + your branding), or authorized domestic distributor/wholesaler (lower MOQ, faster replenishment, higher unit cost).
- **Sourcing directories**:
  - *Domestic (US)*: Thomasnet, Maker's Row, industry trade associations, regional Manufacturing Extension Partnership (MEP) centers, trade shows.
  - *International*: ImportYeti / US customs bill-of-lading records (to verify real export history and current US customers), verified trade shows, sourcing agents with transparent fees, and vetted B2B platforms (always verify factory vs trading company).

Done when the spec sheet, target volume, target landed cost, and regulatory checklist are written before issuing any RFQ.

## 2. Vet suppliers before paying a deposit

Run a structured vetting screen on every shortlisted vendor (3 to 5 quotes minimum for meaningful comparison):

1. **Legal entity & factory verification**: legal company name, physical plant address, business license/registration, and whether they are the actual manufacturer or a trading intermediary.
2. **Trade references & export history**: 2 to 3 current customers (or US import records) making comparable complexity goods.
3. **Insurance & tax docs**: for US vendors, request a signed **Form W-9** and **Certificate of Insurance (COI)** showing Commercial General Liability and Product Liability coverage (and name your company as Additional Insured where required).
4. **Compliance certifications**: verify active certificates directly with the issuing body (ISO 9001, cGMP, SQF/FDA facility registration, UL/FCC test reports) rather than trusting an unverified PDF.
5. **Sample validation**: order paid pre-production samples from top 2 to 3 finalists and test against every written tolerance before placing a production deposit.
6. **Factory audit**: for large overseas orders, budget a third-party on-site factory audit (SGS, QIMA, Intertek, Bureau Veritas) before wiring significant funds.

Done when every finalist has passed entity, compliance, and physical sample verification (or open risks are explicitly flagged).

## 3. Issue an RFQ and compare true landed cost

Use `skills/suppliers/references/supplier-rfq-template.md` so every supplier quotes on identical specifications, packaging, quantities (for example 500 / 2,000 / 5,000 tiers), and **Incoterms 2020**:

- **EXW (Ex Works)**: buyer pays and bears risk from factory door (highest buyer logistics burden).
- **FOB (Free On Board, named port)**: supplier clears export customs and loads onto the vessel; buyer controls ocean/air freight, insurance, and US import clearance. Often gives the best cost transparency and freight control for importers.
- **CIF (Cost, Insurance, Freight)**: supplier pays freight to destination port, but risk transfers at origin loading and destination port fees can hide markups.
- **DDP (Delivered Duty Paid)**: supplier handles freight, customs, and duties to your door; convenient for small runs, but verify the supplier is legally compliant as Importer of Record and is not under-declaring customs value (which creates serious CBP liability).

Compute apples-to-apples landed cost for every quote with `skills/business-finance/scripts/biz_calc.py`:

```bash
python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py landed-cost \
  --unit-price <PRICE> --quantity <QTY> --freight <FREIGHT> \
  --tariff-rate <RATE> --customs-fees <FEES> --insurance <INS> \
  --packaging-per-unit <PKG> --tooling <TOOLING> --defect-rate <DEFECT> \
  --target-price <RETAIL_OR_WHOLESALE_PRICE>
```

- **Verify tariffs live**: look up the exact 10-digit HTS code and current MFN + Section 301/232/reciprocal duty rates on `https://hts.usitc.gov/` (label tariff rates `In flux` and record the read date; confirm final HTS classification with a licensed US customs broker).
- Never compare an EXW quote against a DDP quote without normalizing freight, broker fees, duties, insurance, packaging, tooling amortization, and expected defect/shrinkage rate.

Done when every shortlisted supplier is ranked in one side-by-side table by `landed_cost_per_sellable_unit`, gross margin, MOQ, lead time, and payment terms.

## 4. Lock quality, payment terms, IP, and continuity

Before issuing a Purchase Order (PO) or Supply Agreement (cross-check `skills/business-law/SKILL.md`):

- **Payment terms**: avoid 100% wire upfront on unproven suppliers. Standard structures: 30% deposit / 70% **after passing third-party pre-shipment inspection** (or upon copy of Bill of Lading), Trade Assurance/escrow, Letter of Credit for large orders, or Net 30/60 once trust is established.
- **Golden sample sign-off**: approve, sign, date, and seal two identical physical **golden samples** (one kept by buyer, one at the factory) as the binding visual and dimensional reference for mass production.
- **Pre-shipment inspection (AQL)**: specify **ANSI/ASQ Z1.4 / ISO 2859-1** Acceptable Quality Limits in the PO (commonly `0% Critical / 2.5% Major / 4.0% Minor` for consumer goods, stricter for safety/medical/precision parts) and tie final balance release to a passing inspection report.
- **Defect remedies & chargebacks**: define exact remedy (rework, replacement at supplier's freight cost, or credit/refund) and late-delivery penalties.
- **IP & mold/tooling ownership**: if you pay for custom molds, dies, firmware, or CAD files, put explicit written ownership, exclusivity, and return-on-demand clauses in the Supply Agreement (plus local-language NNN agreement for overseas factories reviewed by qualified counsel).
- **Dual-sourcing & reorder point**: qualify a backup supplier for any SKU over 20% of revenue. Calculate safety stock and reorder triggers with:

```bash
python3 <homobonus-dir>/skills/business-finance/scripts/biz_calc.py reorder \
  --daily-sales <AVG> --lead-time-days <LEAD> \
  --max-daily-sales <MAX_SALES> --max-lead-time-days <MAX_LEAD> \
  --on-hand <CURRENT_STOCK>
```

- **Hard stop**: draft RFQs, scorecards, and PO checklists only; never send RFQs, approve wires, release deposits, or sign supply contracts autonomously.

Done when supplier selection, landed-cost math, AQL/payment protections, and reorder point are documented and ready for owner approval.
