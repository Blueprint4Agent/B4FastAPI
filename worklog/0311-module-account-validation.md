# Commit Title

refactor(backend): move input validation into domain value objects

# Changed File Scope

Account, API key, billing and inquiry routes, shared email and validation errors, module value objects, registration and reset workflows, HTTP handlers, architecture checks, tests and bilingual guides.

# Reason

Remove the validation relay and enforce input policies independently of HTTP.

# Design

User, identity and billing share an email value. Reject invalid billing profile email before opening the payment provider. Credential uses its own domain Password value for signup, both login transports, change and reset. Credential prepares new passwords before writes or token consumption. User owns location checks. Use the User domain Nickname value on signup, profile edits and new OAuth accounts. Generate a non-identifying fallback only for invalid provider names. APIKeyName strips surrounding whitespace and rejects empty or oversized names before key generation, persistence and publication. Move keyboard bindings, region codes, verification codes, inquiry text and billing address rules into immutable module values. Keep request schemas and typed HTTP parsing. Validate before persistence or provider access. Exclude payment identifiers. Map field failures to 422 without echoing secrets. Keep input types at the HTTP boundary.

# Verification Plan

Verify that only Email is shared and cross-module password and nickname imports are rejected. Exercise module and API validation including both login transports, token reuse after rejection, OpenAPI comparison, architecture checks, make verify-plan and make verify.

# Impact

Removing schema metadata broke pinned consumer compatibility, so retain it as documentation only. Domain failures report one field without the submitted input. Login now rejects weak passwords with 422 before digest verification. New and edited names must satisfy the 2–50 character nickname format. Existing names are untouched. No storage migration or frontend code changes planned.

# Loop Alignment

Verify invalid profile, inquiry and billing submissions and code validation before challenge access. Verify API key name handling and nickname normalization and rejection, OAuth fallback and linked account preservation, auth requests, rejected writes, token and notification ordering. No event or task implementation changes.

# Verification

- make verify-plan and make verify passed against the main merge base (15 commands including matching checks reused). Backend tests reported 702 passed, 4 warnings. All 30 architecture tests passed. git diff --check passed.
- OpenAPI and Swagger matched previous snapshots and make contract-check passed. Manually confirmed that request models accept strings that modules reject. Verified field errors, no mail for invalid addresses with email enabled and successful reuse of the reset token after a rejected password.
- Reviewed access gates before module calls. Disabled mail delivery skips the resend workflow, including address lookup. Both login transports rejected weak passwords. Invalid billing profile email triggered no repository or payment provider calls. Billing form whitespace trimming remains unchanged. No live payment provider, SMTP or browser exercise because the change is internal to account processing and mail integration tests use a recording queue.
- Nickname and OAuth scenarios passed with mocked providers. Tested invalid API key labels before generation, trimming, symbols, length boundaries and persistence. No live OAuth calls. Verified unchanged OpenAPI and Swagger after both changes.
- All 56 focused value and integration tests passed. Verification rejected malformed codes before challenge access. Checked shortcut conflicts and persistence, region clearing, inquiry normalization and pre-provider address rejection. No live Stripe credentials used. OpenAPI and Swagger matched their snapshots.
- After moving Password and Nickname, 56 focused tests passed. Checked that only Email remains shared by User, Identity and Billing. Architecture tests reject cross-module access to private values. Full branch verification and contract checks passed again.
