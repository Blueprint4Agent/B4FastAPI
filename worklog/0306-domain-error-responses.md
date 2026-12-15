# Commit Title

refactor(routers): map domain errors directly to HTTP responses

# Changed File Scope

Router error handling, HTTP contracts, domain message variants, tests, architecture guard and backend guides.

# Reason

Remove duplicate transport exceptions and repeated domain classification.

# Design

Use the domain error code to look up public HTTP metadata once. Preserve message variants, OAuth redirects, sanitized server errors, logging, Swagger and client model names.

# Verification Plan

Compare client and Swagger schemas, test HTTP and OAuth failures and run make verify-plan and make verify from the main merge base.

# Impact

No schema migration or client change intended. Retire app.routers.errors.

# Loop Alignment

HTTP failures and authentication dependencies are affected. Verify SSE and worker contracts through regression tests. No changes to persistence, task execution or frontend runtime.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify passed all 15 commands after fixing a shadowed name and isolating test routes from the mounted frontend. Unchanged frontend checks reused matching receipts. Backend and architecture suites, the OpenAPI baseline, packaging and git diff --check passed.
- Compared all 57 HTTP statuses and default error bodies with the previous definitions using a local FastAPI client. Swagger matched the pre-change schema. Billing config and inquiry creation retain explicit response groups for generated clients.
- Tested different public messages for the same code and sanitized fallback for unregistered errors. No live OAuth, broker or email requests were needed for HTTP mapping. No persistence, worker, event delivery or frontend changes.
