# Commit Title

refactor(auth): separate mixed credential owner verification

# Changed File Scope

Request guard, authentication service, VerifyCredentialOwners, Authorization module, HTTP error mapping, tests and guides.

# Reason

Move the identity comparison out of the HTTP guard and retain the existing API key error contract.

# Design

Pass the two authenticated owner IDs through the service and use case. A pure policy checks equality. Map its domain exception through the API key handler.

# Verification Plan

Check matching and mismatched owners with unit and HTTP tests. Run make verify-plan and make verify against main.

# Impact

Preserve single credential paths, authentication order, bootstrap guards and public responses. No data migration.

# Loop Alignment

Request loop only. No new persistence, event, background, desktop or UI work.

# Verification

- Fixed import ordering after the first lint run. make verify-plan and make verify passed against 6de3dfc including architecture, harness, environment, initialization and contract checks.
- Backend pytest reported 566 passed, 19 warnings in 69.79s (0:01:09). Includes owner equality, mismatch without ID disclosure and existing mixed HTTP credential coverage.
- Reviewed guard ordering and exception registration through main.py. No cross-module repository access, transaction, event or task changes. Live deployment and UI checks omitted for this backend-only policy change.
