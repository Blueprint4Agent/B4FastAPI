# Commit Title

refactor(user): move profile location validation into user policy

# Changed File Scope

User domain and module, account validation, profile router, architecture checks, tests and bilingual documentation.

# Reason

Keep the pinned catalog and profile location rules with the user module.

# Design

Expose the user policy through account validation for FastAPI field errors and enforce it before module writes. Preserve omitted fields and clearing semantics.

# Verification Plan

Run profile tests, architecture checks, catalog comparison, make verify-plan and make verify.

# Impact

No schema, storage, migration or public API changes expected.

# Loop Alignment

Profile PATCH and GET cover the request loop. No event, background task or frontend behavior changes.

# Verification

- make verify-plan and make verify passed against bb2943c83085a838e5e9c00002c82e0e3c3b1e32. The plan covered 15 commands with matching checks reused. Backend tests passed (644 with 4 warnings), as did 30 architecture tests and contract checks.
- All 11 targeted tests passed. Compared the catalog (4,387 distinct codes), loader and license byte for byte with HEAD. Swagger matched the prior snapshot. git diff --check passed.
- Reviewed the profile request, field error and repository write path. No manual browser checks because no UI or API contract changed.
