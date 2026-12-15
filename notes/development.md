# Development and verification

## Change-scoped verification

`make verify-plan` shows affected **areas**, application regression depth, and selected
commands. `python3 scripts/verification.py plan --json` also exposes each changed
file's ownership. `make verify` runs that plan. Git governance remains mandatory.

## Ownership and regression depth

The backend selector still recognizes legacy domain paths. Changes under
`app/modules/` and `app/usecases/` fall back to broad checks when the selector
cannot isolate their impact. Use `make verify-plan` to inspect actual coverage.

Area and depth are independent: an authentication change keeps broad application
regressions without automatically running unrelated editor or discovery tooling.
Plans compose the union of all changed areas, including pinned and dirty child changes.

| Changed area                                                             | Selected checks                                                                                                                                   |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ordinary Markdown documentation (excluding governance guides)            | UTF-8, whitespace and JSON checks; no runtime dependencies                                                                                        |
| AGENTS/domain/test guides, repository skill Markdown, Git hooks                   | Governance/harness fixtures plus text validation                                                                                                  |
| Existing locale string values with identical shape/placeholders/markup   | Text/JSON only                                                                                                                                    |
| Locale key/shape changes                                                 | Broad frontend application checks, unit/UI and production-route tests                                                                             |
| Backend application/tests/migrations/dependencies                        | Independent domain lint/architecture/tests/contracts; shared security/data changes retain complete backend suite                                  |
| Frontend application/auth/API/shared state                               | Application static/type/API/format checks, unit tests; UI/browser and production routes according to depth                                        |
| Contracts                                                                | Consumer baseline/breaking changes: contract/types/app/unit/production routes; parent-verified additive provider-only changes: consumer api-check |
| Docker/deployment                                                        | Env/initializer checks and fake-Docker orchestration tests; no live deployment                                                                    |
| Public discovery tooling                                                 | Discovery fixtures and isolated static build/browser checks; parent IndexNow tools have separate publication checks                               |
| Style studio                                                             | Application regression checks, editor file-access fixtures and editor browser suite                                                               |
| Branding                                                                 | Public identity fixtures, production build/routes; parent adds isolated customized build                                                          |
| Verification harness                                                     | Classifier, scheduler, receipts and governance fixtures                                                                                           |
| Shared build inputs (Makefile/Vite/dependencies/CI) or unknown ownership | All repository areas                                                                                                                              |

The application risk levels remain `none/docs/copy/behavior/ui/full` for existing
consumers. `full` depth means broad application coverage; `VERIFY_FULL=1` means
**all areas**. Root and nested AGENTS guides and `.agents/skills/**/*.md` are governance;
other ordinary Markdown is text only. Executable/config skill files retain the
unknown-path fallback until their impact is explicitly registered. A missing comparison revision expands to all areas. Invalid/deleted
locale data expands application checks; malformed JSON also fails lightweight validation.
Shared CSS retains broad app checks; shared app.css changes additionally select style studio and discovery because both
consume its tokens/styles. Domain-owned CSS uses actual runtime consumers and existing coverage, as described below.
Structural changes to discovery/home.project locale data and editor API/locales select
their actual tool consumers too. Unknown impact within the app retains
broad app suites. No manual skip/downgrade flag is provided.

Existing reviewed billing/admin selections remain supported. Backend domain selection follows the strict #152 policy below; shared auth/security/data regressions remain complete. A new locale key does not imply that browser tests can be skipped.

## Commands and compatibility

```sh
make verify-plan
make verify
VERIFY_BASE=$(git merge-base origin/main HEAD) make verify
VERIFY_FULL=1 make verify
VERIFY_FULL=1 VERIFY_JOBS=1 make verify # identical checks, sequential command lanes
python3 scripts/verification.py plan --json
```

The default comparison includes staged, unstaged and untracked changes against HEAD.
Use VERIFY_HEAD for an immutable endpoint. Manual Actions/CI keep all areas and
ignore receipts. `--domain backend|frontend` retains separate manual CI jobs;
root governance is validated independently of application-domain filtering.

`check-app` runs static application policy, types, formatting and generated API drift
without unrelated harness fixtures. `verification-harness-test` runs isolated Python
fixtures; `app-tooling-test` runs static-checker fixtures. `test-production` builds and
checks production routes. Existing `check`, `hooks-test`, `test-routes` and other
standalone Make commands remain available; `test-routes` still includes discovery.

## Bounded parallel execution

The runner defaults to `VERIFY_JOBS=2`. Independent backend checks can overlap the
ordered frontend pipeline. `VERIFY_JOBS=1` / `--jobs 1` keeps sequential scheduling
for comparison or constrained machines. This controls command lanes, not individual
test worker counts. Backend pytest remains sequential: no xdist dependency or
unverified DB/process isolation change is introduced.

Frontend generators, checks, builds, browser suites and isolated custom-brand builds
retain order. Browser suites share report output/fixed ports; they must not run as
separate concurrent commands. Packaging waits for all preceding checks, including
backend static-serving tests, before replacing backend dist. The app Playwright
config enables `fullyParallel` for independent browser contexts while retaining the
existing worker budget (CLI `--workers` remains supported). Production/editor/
discovery suites retain their existing scheduling.

On failure, no new commands start; already-running commands finish before the runner
returns nonzero. Downstream packaging cannot run after failure. Each invocation has
its own log directory in `.git/verification-logs/run-*`; concise progress prints
command durations and the final wall time, with failure excerpts and complete logs.
Do not start two verification runners concurrently against the same checkout.

Playwright's independent-case scheduling follows its [parallelism documentation](https://playwright.dev/docs/test-parallel).
Browser fixtures use per-test contexts and request mocks; no suite-level shared
page, ordered workflow across tests or developer backend is used by app E2E tests.

## Receipts and integration

Successful unchanged local commands may reuse content-bound receipts for up to 24h.
Source/configuration/tool/environment/output changes invalidate them; command scope
is part of the key. Text/Git governance always run. Forced full and CI neither reuse nor save
receipts. Failed commands invalidate their prior receipt.

Follow child-first integration: merge the B4React task PR, then update the parent
pin. Parent contracts and packaging still run. Keep related edits in one task PR,
record selected/omitted checks and reasons, and do not repeat successful unchanged
checks as separate check/test/ci rituals. See [local hooks](#local-git-verification).

## Local Git verification

Run `make hooks-install` after cloning, or use `make init`. Installation sets this clone's
`core.hooksPath=.githooks`; hooks are versioned but Git does not enable them on clone.
The B4FastAPI installer also installs hooks in the initialized B4React submodule.
A different existing hooksPath is never silently replaced.

- `commit-msg`: Conventional Commit title/body. Integration merges are exempt.
- `pre-push`: require a clean tree (including submodules/untracked files), verify that every
  pushed ref points to checked-out HEAD, fetch the push remote's main and use its merge base
  for the complete branch comparison. Validate each non-merge commit, then run the existing
  `make verify-plan` / `make verify` classifier. Missing history/network/dependencies or failed
  checks block the push. Commit/stash changes or switch to the desired ref and retry.
- PR title/body edits: use `PR_NUMBER=123 make git-governance-pr-check` after creating/editing
  a PR and immediately before merging. It checks actual remote metadata against local HEAD.
  Planned metadata can still be checked with PR_TITLE and PR_BODY_FILE.

Docs/copy remain cheap; behavior, UI and protected changes retain their existing scope.
Tests are not downgraded or replaced by hook-only smoke checks. `make hooks-test` tests actual
Git hook failure paths and successful pushes in isolated repositories. It joins full verification.

`make verify` stores successful command receipts under the repository Git directory in
`verification-receipts/`, plus logs in `verification-logs/`. A receipt lasts at most 24 hours
and includes command, source bytes/modes, docs, local environment/public branding files,
tool/environment context and build-output digests when relevant. New/deleted/modified code or config, changed tools, expired/corrupt
receipts, missing build output or a failed rerun prevent reuse. Parent delegated commands can
reuse identical child command receipts. Parent branding, contract and packaging targets still
run as needed. Receipts are local optimization evidence, not signed CI attestations.
`VERIFY_FULL=1 make verify` forces a fresh full run; manual GitHub runs never use local receipts.

GitHub workflows run only through Actions → Run workflow (or `gh workflow run`). Governance
requires a PR number; Build can validate a ref/PR and publishes an image only when requested;
Desktop Build is manually dispatched for the selected ref. No automatic PR/push/schedule/tag/
release execution remains. Main still requires PRs and resolved conversations and forbids
branch deletion/force pushes; required CI statuses are removed, with zero required approvals.

Hooks can be bypassed or not installed; GitHub therefore no longer guarantees that a merged
commit passed checks. Agents and contributors must install hooks, record test results,
run actual PR metadata checks and merge through PRs. Do not skip hooks in normal work.

Receipt v2 canonicalizes duplicate PATH entries and Git's injected helper directory, while
retaining PATH precedence, actual tool versions/resolution and environment/config changes.
Use the same shell/toolchain for child and parent commands; a different Python installation
is a valid cache miss. Static checks and tests have separate receipts. Scoped test commands
include their complete selected suites/cases. Parent branding precedes child checks and build
and route receipts use the same child command identity. See the scope rules above.

## B4React integration

B4FastAPI owns backend code, its OpenAPI export, integrated packaging, and release workflows.
B4React owns frontend source, tests, desktop shell, a pinned contract, and generated types.
`src/frontend` stores one immutable Git commit reference, not copied source.

## Checkout and development

```sh
git clone --recurse-submodules https://github.com/Blueprint4Agent/B4FastAPI.git
# Existing clones, or after changing parent branches:
git submodule update --init --recursive
make install init
```

The submodule is normally detached. For frontend work, create a named branch inside it,
push to B4React and open its PR. Preserve local edits before changing submodule versions.
After the B4React PR merges:

```sh
git -C src/frontend fetch origin
# Replace the placeholder with the reviewed, merged commit:
git -C src/frontend checkout <reviewed-commit-sha>
make verify-plan
make verify
git add src/frontend
```

Commit the gitlink in the parent repository and open the parent PR. Roll back by reverting
the parent pointer change and initializing submodules again. CI never follows `--remote`.

## Contract update order

1. Change FastAPI declarations and run `make contract-export` in the provider branch.
2. Check compatibility with the pinned consumer using `make contract-check`.
   Unused additions of paths/methods/components may remain provider-only; existing
   operations/components and global fields must remain exact. Existing schema field
   additions are not automatically compatible. See [contract policy](../contracts/README.md).
3. When the frontend adopts an API or existing contracts change, use a B4React branch
   to update its snapshot, immutable provider provenance and generated types/callers.
   Run the child's `make verify-plan` then `make verify`.
4. Merge the child PR first, then update the parent pin and run the parent scoped
   verification. Use VERIFY_BASE for the full branch; integration still owns contracts
   and packaging even when valid child receipts are reused.

Schema compatibility does not replace authentication, error, cookie, redirect,
readiness or SSE behavior review. Other providers own their contract implementation
and dist packaging adapter.

## Build ownership

`make frontend-build` writes only child dist. `make frontend-package` builds and copies
it to `src/backend/app/static/dist`; `make build` includes this integrated packaging.
Docker multi-stage builds perform their own copy. Separate static hosting may deploy
child dist directly with an appropriate API URL and backend CORS/cookie configuration.
