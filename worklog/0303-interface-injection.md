# Commit Title

refactor(modules): isolate persistence and resolve interfaces automatically

# Changed File Scope

Runtime injection, modules, infrastructure adapters, workflows, workers, architecture checks, guides and tests.

# Reason

Remove object assembly from package imports. Keep use cases and modules independent of implementation types and construction order.

# Design

Discover typed providers and module implementations at runtime. Resolve constructor arguments by contract. Keep shared clients, transaction-local sessions, per-operation policies, storage and write locking. No schema or transport changes.

# Verification Plan

Run isolated import, resolution, duplicate and missing provider, transaction and integration checks. Run make verify-plan and make verify against main.

# Impact

Both API and worker entry points must resolve the same contracts without loading adapters during interface import.

# Loop Alignment

Check auth, profile storage, inbox and key events, lifecycle mail and background jobs. No UI changes.

# Verification

- VERIFY_BASE=bb2943c make verify-plan and make verify passed. Backend 631 passed, 5 warnings. Architecture checked 434 Python files and passed 24 tests. Ruff, initialization, verification harness, environment, pinned frontend and OpenAPI contracts passed.
- Confirmed interface-only constructors on 17 module classes. Resolved all 71 concrete use cases with a stand-in storage context. AST scan found no direct calls to module or use case constructors in workflows. Fresh processes loaded the API, mail worker and both operator commands.
- Tested duplicate, missing and circular dependencies, isolated imports, exposed signature and storage lifetime. Reviewed shared resources, transaction-local session callbacks, serialized changes, after-commit events, profile cleanup and SMTP task parameters. SQLite and PostgreSQL generated table and index statements compared equal to the pre-migration baseline.
- No live PostgreSQL, SMTP, OAuth or Stripe calls. No UI changes. Supersedes package assembly in 0302. Stages 0301–0303 are included in one local commit. No remote publication.
