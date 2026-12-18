"""Patched handler: parent-row lock, Decimal amounts, ES256 JWT audience check.

This is the clean-room fix for EDIFIC-ADV-2026-002:
- SELECT ... FOR UPDATE on tenant_limits row (parent-row lock)
- Decimal-typed amounts (no float rounding)
- ES256-bounded JWT with expected audience
- 24h rolling velocity sum per tenant
- Tenant-scoped vendor lookup
"""

from decimal import Decimal
from typing import Any

ALLOWED_ALGS = ["ES256"]
EXPECTED_AUD = "https://mcp.pay.internal/v1"
DAILY_LIMIT_EUR = Decimal("1000.00")


def check_session_claims(bearer_token: str, jwks_public_key: str) -> dict:
    import jwt  # type: ignore

    return jwt.decode(
        bearer_token,
        jwks_public_key,
        algorithms=ALLOWED_ALGS,
        audience=EXPECTED_AUD,
        options={"require": ["exp", "iss", "sub", "aud", "tenant_id"]},
    )


def patched_approve_payout(
    ctx: Any, vendor_id: int, amount_eur: Decimal, idempotency_key: str
) -> str:
    """Approves a SEPA payout with tenant isolation and velocity cap."""
    claims = check_session_claims(ctx.bearer_token, ctx.jwks_public_key)
    tenant_id = claims["tenant_id"]

    if "finance:payout_approve" not in claims.get("scope", "").split():
        raise PermissionError("Caller lacks finance:payout_approve scope")

    if amount_eur <= Decimal("0.00"):
        raise ValueError("amount_eur must be positive")

    with ctx.db.transaction():
        with ctx.db.cursor() as cur:
            # Parent-row lock: serialize per tenant
            cur.execute(
                "SELECT tenant_id FROM tenant_limits WHERE tenant_id = %s FOR UPDATE;",
                (tenant_id,),
            )
            if cur.fetchone() is None:
                raise PermissionError("Tenant payout limit row missing")

            # 24h rolling velocity sum per tenant
            cur.execute(
                """
                SELECT COALESCE(SUM(amount_eur), NUMERIC '0.00')
                FROM payout_outbox
                WHERE tenant_id = %s
                  AND created_at >= NOW() - INTERVAL '24 hours';
                """,
                (tenant_id,),
            )
            rolling_24h = cur.fetchone()[0]
            if rolling_24h + amount_eur > DAILY_LIMIT_EUR:
                raise PermissionError("4-eyes approval required: 24h rolling cap exceeded")

            # Tenant-scoped vendor lookup — no cross-tenant IBAN rewrite
            cur.execute(
                """
                SELECT iban FROM vendors
                WHERE id = %s AND tenant_id = %s;
                """,
                (vendor_id, tenant_id),
            )
            vendor = cur.fetchone()
            if vendor is None:
                raise PermissionError("Vendor not found for this tenant")

            cur.execute(
                """
                INSERT INTO payout_outbox (tenant_id, vendor_id, amount_eur, idempotency_key)
                VALUES (%s, %s, %s, %s);
                """,
                (tenant_id, vendor_id, amount_eur, idempotency_key),
            )

    return "QUEUED"


if __name__ == "__main__":
    print("Patched handler — safe defaults for SEPA payout approval.")
