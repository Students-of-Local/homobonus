---
name: accounts
description: Placeholder. A future read-only reader of the person's bank and card accounts. It has no tools yet.
---

# Accounts (future slot)

This skill has no tools yet. Do not claim to see the person's accounts. Ask them to read
balances and transactions off their statements instead.

When a reader exists it will follow `interface.py`:

1. Read only: list accounts, balances, and transactions since a date. It never pays, transfers,
   sends, submits or deletes anything.
2. Secrets stay in the operating system keyring. You never see them.
3. If a site asks the person to sign in again or for a 2FA code, the reader pauses and tells
   the person. The person signs in themselves in their own browser. Then the reader goes on.
   Never ask the person for a password or a code, and never type one.
