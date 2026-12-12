---
name: taxes
description: Prepare (never file) a 2025 US federal Form 1040, Pennsylvania PA-40 and Erie, PA local earned income tax return from the person's tax documents, using calculator tools for every number.
---

# Prepare a 2025 tax return (federal, PA-40, Erie local)

You prepare and explain. A person reviews, signs and files. You never file, submit or send a
return, and no tool here can.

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
2. Call `tax_start` with filing status and birth dates (and `municipality` if not Erie City),
   and `text`: the person's own words about their filing status, birth dates and who lives with
   them, exactly as given. Code checks the status and dates against those words.
3. For each tax form (W-2, 1099, 1098-T, 1098-E, 1098, SSA-1099 and the rest), call
   `tax_read_document` with the form's text. If it answers `also_says`, enter those amounts
   as its `note_rest` says. If it answers `not_read`, tell the person a preparer must enter
   those boxes.
   - Self-employment income and costs that are not on a form: `tax_add_business`.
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
   answers about earlier education credits as `answers`.
5. Deductions and payments: `tax_set_deductions`, `tax_set_payments`, `tax_add_529`.
6. Call `tax_compute`.
7. Report: refund or amount owed for federal (f1040.34 or f1040.37), PA (pa40.29 or
   pa40.26) and local (eit.14 or eit.16); then every flag; then "Prepared only. Not filed.
   A person must review, sign and file."
8. When asked why a number is what it is, call `tax_explain` with the line key.

## Where to file (for the person, not for you)

- Federal: IRS (the person files, for example through IRS Free File or a VITA site).
- PA-40: PA Department of Revenue (myPATH).
- Erie City local EIT: Berkheimer Tax Administrator, form CLGS-32-1, due April 15, 2026.
