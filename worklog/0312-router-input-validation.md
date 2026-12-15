# Commit Title

refactor(backend): validate request fields and pass email values through use cases

# Changed File Scope

HTTP input schemas, error handler, account and billing workflows, user and identity persistence, architecture checks, tests and bilingual documentation.

# Reason

Reject malformed requests early and reuse the shared Email without exposing module-specific domains.

# Design

Use Pydantic runtime constraints, preserve normalization order, construct Email at entry and unwrap at external adapters. Map validation failures to safe field errors. Keep module validation for non-HTTP callers.

# Verification Plan

Check form validation, masking, direct calls, OpenAPI comparison, architecture tests, make verify-plan and make verify.

# Impact

Malformed input can return 422 before application access checks. Preserve valid request, database and response formats.

# Loop Alignment

Test requests and failed writes before mail, payment and login operations. No new tasks, events or frontend changes.

# Verification

- Passed make verify-plan and make verify with VERIFY_BASE set to the merge base with main. All 15 commands passed or reused valid receipts, including backend tests (707 passed, 4 warnings), architecture tests (31 passed), lint, formatting and contract checks.
- Passed git diff --check and exact comparison of app.openapi() and swagger_schema(app) with the pre-change snapshots.
- Covered early rejection, sensitive field redaction, normalization and Email reuse. No live provider calls or manual browser tests for this backend validation change.
