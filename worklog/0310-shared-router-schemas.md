# Commit Title

refactor(routers): group shared request and response schemas

# Changed File Scope

Router schemas, pagination, route imports, main, tests, architecture checks and backend guides.

# Reason

Make reusable HTTP formats easy to find above v1.

# Design

Group shared responses including PageResponse under routers/common, separate forms and nested types, and import email validation from the use case. Keep endpoint-specific models local.

# Verification Plan

Check architecture, OpenAPI parity and run make verify-plan and make verify against the main merge base.

# Impact

Internal Python imports change. No wire, persistence or deployment changes expected.

# Loop Alignment

Check request validation and response serialization. Domain events, tasks and frontend behavior are unchanged.

# Verification

- make verify-plan and make verify passed against the main merge base with 15 commands including reused checks. Backend tests passed (644 with 5 warnings) and 30 architecture tests passed.
- OpenAPI and Swagger matched the pre-move snapshots. Router lint and format checks passed. Reviewed request imports, response models and unchanged persistence boundaries.
- No manual UI exercise because the wire contract and frontend were unchanged.
