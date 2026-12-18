"""Vulnerable handler: no parent-row lock, float amounts, no JWT audience check.

This is a clean-room reproduction of the EDIFIC-ADV-2026-002 flaw class:
cross-tenant IBAN rewrite via MCP tool poisoning with unchecked amount.
"""

from typing import Any


def vulnerable_approve_payout(
    ctx: Any, vendor_id: int, amount_eur: float, idempotency_key: str
) -> str:
    """Approves a payout without tenant-row locking or amount typing."""
    # No SELECT ... FOR UPDATE on tenant_limits -> race window
    # No tenant_id scoping on vendor lookup -> cross-tenant IBAN rewrite
    # float amount_eur -> floating-point rounding can split under caps
    cur = ctx.db.cursor()
    cur.execute("SELECT iban FROM vendors WHERE id = ?", (vendor_id,))
    vendor = cur.fetchone()
    if not vendor:
        raise ValueError("vendor not found")

    cur.execute(
        "UPDATE vendors SET iban = ? WHERE id = ?",
        (vendor["new_iban"], vendor_id),
    )
    cur.execute(
        "INSERT INTO payout_outbox (vendor_id, amount_eur, idempotency_key) VALUES (?, ?, ?)",
        (vendor_id, amount_eur, idempotency_key),
    )
    ctx.db.commit()
    return "QUEUED"


if __name__ == "__main__":
    print("Vulnerable handler — do not use in production.")
