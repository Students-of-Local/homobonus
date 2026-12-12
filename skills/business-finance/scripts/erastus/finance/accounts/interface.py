"""Interface for a future account reader. No implementation ships yet.

Rules every implementation must keep:

1. Read-only. A reader lists accounts, balances and transactions. No method that pays,
   transfers, sends, submits or deletes anything exists on `AccountReader`, and none may be
   added. `tests/test_accounts_interface.py` fails if one appears.
2. Secrets live only in the operating system keyring (`CredentialStore`), never in plain files,
   logs, the session dict, or anything a model can read. `delete` there removes a stored secret
   from the keyring; it touches no bank account.
3. When a site's session expires or asks for two-factor authentication, the reader raises
   `SessionExpired` and a `ReauthFlow` takes over: pause, tell the person, the person signs in
   themselves in their own browser, then resume. The reader never types a password or a 2FA code.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    kind: str  # checking, savings, credit_card, loan
    institution: str


@dataclass(frozen=True)
class Transaction:
    date: date
    amount_cents: int  # negative for money out, positive for money in
    description: str
    category: str | None
    account_id: str


class SessionExpired(Exception):
    """The site needs the person to sign in again (expired session or a 2FA prompt)."""

    def __init__(self, site_key: str, reason: str = "session expired"):
        super().__init__(f"{site_key}: {reason}")
        self.site_key = site_key
        self.reason = reason


@runtime_checkable
class AccountReader(Protocol):
    """Read-only access to one institution's accounts."""

    site_key: str

    def list_accounts(self) -> list[Account]: ...

    def balances(self) -> dict[str, int]:
        """Account id to current balance in cents."""
        ...

    def transactions(self, since: date) -> list[Transaction]: ...


@runtime_checkable
class CredentialStore(Protocol):
    """Secrets by site key. Implementations must use the OS keyring, never plain files."""

    def get(self, site_key: str) -> str | None: ...

    def put(self, site_key: str, secret: str) -> None: ...

    def delete(self, site_key: str) -> None:
        """Remove the stored secret for this site from the keyring."""
        ...


@runtime_checkable
class ReauthFlow(Protocol):
    """Graceful re-sign-in after `SessionExpired`, driven by the person, not the reader.

    Order: `pause` the reader's work, `tell_person` what happened and which site, then
    `wait_for_person` while they sign in themselves in their own browser (including any 2FA
    code they receive), then `resume` the read that was interrupted. No method takes a
    password or a code as an argument.
    """

    def pause(self, error: SessionExpired) -> None: ...

    def tell_person(self, site_key: str, message: str) -> None: ...

    def wait_for_person(self, site_key: str, timeout_seconds: int) -> bool:
        """True once the person says they signed in; False on timeout."""
        ...

    def resume(self, site_key: str) -> None: ...
