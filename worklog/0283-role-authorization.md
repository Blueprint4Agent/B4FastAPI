# Commit Title

refactor(auth): move administrator and directory access rules into authorization

# Changed File Scope

Authorization domain, module, use case, existing FastAPI role guards, tests and backend guides.

# Reason

Keep role decisions in one domain policy while preserving the two existing access levels.

# Design

Use the authenticated request role as input. Route guards select an operation. AuthorizeUser delegates to a stateless Authorization module. The principal applies policy and raises a domain error with the existing 403 details. No database lookup or infrastructure registration.

# Verification Plan

Check role and permission combinations, unknown roles, exact error details, bearer and API key paths and current role changes. Run make verify-plan and make verify against main.

# Impact

Preserve HTTP endpoints, role names, error responses and authentication order. Exclude mixed credentials, production bootstrap and inquiry ownership rules.

# Loop Alignment

Request authorization only. No persistence, worker, event, frontend or desktop changes.

# Verification

- Focused role tests passed (11), including both credential types across all five routes for a manager.
- make verify-plan and make verify against 6de3dfc passed. Backend pytest reported 564 passed and 18 warnings. Architecture, lint, format, harness, environment, initialization and contract checks passed.
- Reviewed guard wiring, service assembly, domain error mapping registered from main.py and module imports. No new persistence, cross-service private access or worker/event paths.
- git diff --check passed. No live deployment or UI checks because this change only moves server-side role rules and preserves the API contract.
