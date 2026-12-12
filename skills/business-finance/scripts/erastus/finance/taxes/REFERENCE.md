---
name: taxes
description: Prepare (never file) a 2025 US federal Form 1040, Pennsylvania PA-40 and Erie, PA local earned income tax return from the person's tax documents, using calculator tools for every number.
---

# Prepare a 2025 tax return (federal, PA-40, Erie local)

You prepare and explain. A person reviews, signs and files. You never file, submit or send a
return, and no tool here can.

## Host setup

Collect one return at a time. Keep the original user messages in memory separately from
model arguments. Ask for one profile message first, then one message per form or answer.
Omit personal identifiers. Never request a Social Security number. Ask only about validity.

With `skills/business-finance/scripts` on the Python path, the host starts a fresh session
for each return. Only the functions in `TOOLS` belong in the model's tool list.

```python
from erastus.finance.taxes.tools import TOOLS, session_from_user

session = session_from_user(user_messages)
call = {tool.name: tool.call for tool in TOOLS}
result = call["tax_start"](profile, session)
```

Use that session for subsequent calls. Never derive `user_messages` from tool calls or
model output. If the host cannot capture originals, stop. Repeating `tax_start` with
the same profile keeps the facts and original messages. Only the host can change returns.
To correct a source, start a fresh session with all corrected
originals and replay intake. Do not carry an estimate across a change.

## Rules

1. Never do tax arithmetic yourself. Every number on a return comes from `tax_compute`.
2. Never copy box numbers. Pass each form's text to `tax_read_document` exactly as written;
   code reads the boxes. For amounts not on a form, pass the person's words as `text`.
3. One tool call per document. Two W-2s are two `tax_read_document` calls.
4. If a tool answers with `error`, fix that argument and call it again. Do not guess around it.
5. A form this skill does not cover (SSA-1099, 1099-R, 1099-B, 1099-K, 1095-A, K-1) is recorded
   by `tax_read_document` or `tax_note_document`. Do not try to fit it into another tool.
6. Show every flag from `tax_compute`. A REFUSE flag means a person must prepare that part.
7. Do not give investment advice or choose a filing status for someone. Ask them.

## Steps

1. Call `tax_interview` and ask the person every question it lists.
2. Pass the complete profile as `text` to `tax_start`. Enter the filing status, birth dates
   and `municipality` from one statement such as `I live in ERIE CITY.`
   Have the person include `taxpayer_ssn_valid=yes`
   or `taxpayer_ssn_valid=no`, and the same yes/no format for `main_home_us` and, for a
   joint return, `spouse_ssn_valid`. Pass matching booleans. Never supply answers for them.
3. For each tax form (W-2, 1099, 1098-T, 1098-E, 1098, SSA-1099 and the rest), call
   `tax_read_document` with the form's text. If it answers `also_says`, enter those amounts
   as its `note_rest` says. If it answers `not_read`, tell the person a preparer must enter
   those boxes.
   - Confirm Medicare wages in W-2 box 5, the work municipality in box 20 and local
     wages if local tax was withheld. Resolve every unboxed amount before continuing.
   - For a 1098-E or 1098-T, the person must identify the borrower or student as
     `(taxpayer)` or `(spouse)` in the title. A 1098-T needs explicit checked or unchecked
     states for boxes 8 and 9. Multiple schools for one student require human review.
   - A person must reconcile exempt municipal interest and any PA adjustment.
   - Use `tax_add_business` for each business. Confirm gross receipts including applicable
     1099-NEC payments and the location stated as `I work in MUNICIPALITY.` Pass that
     location as `work_municipality`. Multiple workplaces per person require review.
   - Every `tax_add_business`, `tax_set_deductions`, `tax_set_payments` and `tax_add_529` call
     takes `text`: the person's words or the document text the amounts come from, exactly as
     given. Enter every amount in that text. Code checks each amount and its label against it,
     and checks that the text is in what the person wrote: never write your own summary.
   - Read each form once. If `tax_read_document` answers `error` for a form, call
     `tax_note_document` with the form's name; a person must enter that form. Never type a
     form's numbers yourself.
4. Dependents: one `tax_add_dependent` call per person named in those words, with the name and
   birth date they gave. A dependent told about later takes that message as `text`. A child in
   the words who is never added stops the return for a person. For a 1098-T, pass the person's
   answers as `answers`. Use the exact format
   `taxpayer: aotc_years_claimed=N; completed_four_years=yes/no; felony_drug=yes/no`.
   Use `spouse` for the other filer. Have the person supply the count and each yes or no.
   For each dependent, match `has_ssn` to `NAME born YYYY-MM-DD has a valid SSN` or
   `NAME born YYYY-MM-DD has an invalid SSN`. Append `and lived with me N months`
   in the same sentence and enter `months_lived_with_you`. Partial-year residence
   and invalid SSNs require human review. Never collect the identifier.
5. Use `tax_set_deductions`, `tax_set_payments` and `tax_add_529` for annual amounts.
   Use a single reconciled source for each annual field. For a 529, have the person
   confirm `I contributed $AMOUNT to NAME's 529 plan.` or use `My spouse contributed`
   for the other owner. Use one original message per contribution.
   Use `pa_able_taxpayer` or `pa_able_spouse` for ABLE. A 1098-E already records
   borrower interest. Do not repeat it as a separate payment.
6. Call `tax_compute`. If it returns an error or invalid facts, report the missing
   confirmation or human review needed. Withhold estimates until the checks pass.
7. Report federal (f1040.34 or f1040.37) and PA (pa40.29 or pa40.26) separately.
   Report each local refund and balance due independently. Use eit_tp.14 and eit_tp.16
   for the taxpayer and eit_sp.14 and eit_sp.16 for the spouse. Never net one person's
   refund against another's balance. Show every flag and say "Prepared only. Not filed.
   A person must review, sign and file."
8. When asked why a number is what it is, call `tax_explain` with the line key.

## Where to file (for the person, not for you)

- Federal: IRS (the person files, for example through IRS Free File or a VITA site).
- PA-40: PA Department of Revenue (myPATH).
- Erie City local EIT: Berkheimer Tax Administrator, form CLGS-32-1, due April 15, 2026.
