# EDIFIC-ADV-2026-002

**Silent IBAN Swap & 24h Payout Velocity Structuring via MCP Tool Poisoning**

Independent offensive security advisory from Edific (Lisbon, Portugal).
Canonical advisory: https://edific-systems.com/sample-finding/

## Overview

A poisoned vendor invoice injected into an LLM context can override assistant intent
and cause a privileged write tool to rewrite a cross-tenant vendor IBAN, then split
a payout under a four-eyes cap so standard scanners miss it. The fix is parent-row
locking (`SELECT ... FOR UPDATE` on the tenant limit row), `Decimal`-typed amounts,
ES256-bounded JWT audience validation, and a 24h rolling velocity sum.

## Quickstart

```bash
python3 -m pytest tests/test_adv_2026_002.py -v
```

## Repository structure

- `repro/vulnerable_handler.py` — SQLite handler vulnerable to IBAN swap
- `patch/patched_handler.py` — Patched handler with `Decimal` + `ES256` + parent-row lock
- `tests/test_adv_2026_002.py` — Passing `None`-safe adversarial + authorized happy-path `pytest` suite
- `policy-pack/edific-results.sarif.json` — SARIF v2.1.0 sample output (`EDF-INV-003`)
- `SECURITY.md` — Disclosure policy
- `LICENSE` — MIT

## Disclosure

Report security issues to https://edific-systems.com/.well-known/security.txt or
mailto:hello@edific-systems.com.
