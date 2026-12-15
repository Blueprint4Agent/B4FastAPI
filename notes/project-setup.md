# Initialize a new project

For conversational setup, tell the repository agent **“initialize this project”** or
**“프로젝트 초기화하기”**. Follow [agent-led onboarding](#agent-led-project-initialization) for
staged intake of project intent, screen references, branding, UI/document languages
and feature choices, followed by implementation and verification. No skill installation
is needed. The commands below remain available for direct configuration.

Use this opt-in workflow after copying the blueprint and initializing its frontend submodule (`make frontend-init`). Install the locked dependencies with `make install`. Existing `make init` prepares the pinned frontend submodule and local Git hooks, then creates missing env files; it does not apply project identity.

```sh
cp project.example.json project.json
# Edit the public values in project.json.
make project-plan
make project-init
make project-check
```

`project-plan` validates all inputs and lists affected file paths without writing or printing env values. `project-init` applies the plan, backing up existing changed files under ignored `.project-backups/<timestamp>/`. Repeating it with unchanged inputs makes no changes. `project-check` exits nonzero if generated configuration has drifted; run initialization again to reconcile it. `PROJECT_CONFIG=path/to/project.json make project-init` selects another manifest (logo paths are relative to that manifest). Use root `project.json` for standard CI and Docker builds.

| Field | Effect |
| --- | --- |
| `version` | Manifest format, currently `1` |
| `slug` | Lowercase kebab-case service key; Docker image/Compose project name and telemetry service name |
| `name` | Browser title, public navigation, email brand, API app name, desktop product/window title |
| `short_name` | Shared navbar/sidebar brand wordmark |
| `identifier` | Lowercase reverse-DNS Tauri application ID, e.g. `com.example.myapp` |
| `default_language` | Optional `en` or `ko` UI default; saved user choice wins; omission retains browser detection |
| `features.login` | Existing `LOGIN_ENABLED` backend switch |
| `features.email` | Existing `EMAIL_ENABLED` backend switch |
| `features.oauth` | Existing `OAUTH_ENABLED` backend switch |
| `logo`, `logo_dark` | Optional trusted public image paths under `assets/branding/` |

Names accept letters, numbers, spaces and `_ . & ( ) -`, with limits of 60 and 16 characters. Email/OAuth require login. Enabling these switches does not provision email/OAuth providers: configure SMTP, provider credentials and callback URLs separately. Runtime feature visibility continues to come from the backend `/config` endpoint; no feature-setting UI is added.

Optional logo example:

```json
{
  "version": 1,
  "slug": "acme",
  "name": "Acme",
  "short_name": "ACME",
  "identifier": "com.acme.desktop",
  "features": { "login": true, "email": false, "oauth": false },
  "logo": "assets/branding/logo.svg",
  "logo_dark": "assets/branding/logo-dark.svg"
}
```

SVG, PNG, WEBP and JPEG are supported up to 2 MB per file. Without a dark logo the light logo is used in both themes; without a logo the template assets remain. Removing a logo field restores the default reference; obsolete generated image files are not deleted automatically. Tauri installer/native icons remain separate (`src-tauri/icons`). Source npm/Python/Rust package and module names are not renamed.

The initializer owns only identity and the three feature keys in backend/Docker env files. It preserves existing unrelated values, including database connections and configured secrets, and fills missing template defaults. Missing, blank or `CHANGE_ME` secret keys are generated. Frontend `.env` is synchronized from its own example with existing values preserved. No database is contacted or migrated. Changing the Compose project name creates a different resource namespace: use this for a new copied project, not as a running deployment migration.

Commit the public `project.json` and source logos in the copied parent repository. Keep credentials in ignored env files or deployment secret storage. The parent generates ignored `src/frontend/project.local.json` and `src/frontend/public/project-brand/`; do not commit them into the pinned submodule. `make project-brand`, `make frontend-build`, `make frontend-test-routes` and the Docker branding stage regenerate public build inputs without reading secrets. The Docker path uses root `project.json`. Without a root manifest, existing/default frontend identity is kept. Apply `make project-init` after editing features and restart the backend; restart the frontend dev process or rebuild after identity changes.

B4React can also consume its own local public config independently; see its README. Its Vite/Tauri tooling never reads parent files. Use the npm/Make Tauri launcher for identity overrides; invoking the raw Tauri binary bypasses that wrapper.

Validation: `make project-init-check project-init-test` covers initialization and preservation; `make project-build-test` copies the frontend to a temporary directory and verifies a custom Korean/English brand, logo and production browser rendering with the normal frontend Make hooks. The latter requires installed frontend dependencies and Playwright Chromium. Native packaging requires the normal platform toolchain and is not part of that browser check.

Initialization completion requires the [surface and rollback audit](#initialization-coverage-and-completion-audit), covering configured/fallback identity, console/messages, documentation, language behavior and original assets. Trigger rehearsals use an isolated clone.

## Agent-led project initialization

This is the repository's conversational setup procedure, entered through
[AGENTS.md](../AGENTS.md). A developer says **“프로젝트 초기화하기”** or
**“initialize this project”** to an agent working in their copied/forked repository.
An agent must read and follow AGENTS.md for this routing to work; this is not an
executable listener or an automatic fork/clone event. Do not initialize the blueprint
when asked only to explain, review or change this procedure.

## Select the target and intent

Determine whether the request is actual downstream initialization or a trigger rehearsal.
Reuse explicit context: “init trigger check” means rehearsal. Rehearsals run only in an
independent disposable clone with example env and the pinned child, never in the source
workspace. Do not apply project-specific changes to upstream or open upstream PRs from
that rehearsal. If real initialization is requested inside the upstream template and no
downstream target is known, collect the intended destination before writing product files.
Follow [the coverage and rollback audit](#initialization-coverage-and-completion-audit) before generators
run. For actual targets, create PROJECT_INITIALIZATION_AUDIT.md with the complete surface
inventory and rollback record. Do not create a real service merely to demonstrate intake.

## Intake

Use the developer's conversation language. First read existing public project files
and any `PROJECT_BRIEF.md`, inspect parent/child status, and preserve unrelated edits.
Follow the repository's task-branch rules before writing files.
Ask one stage per turn, skipping questions already answered. A stage can group
closely related choices; do not present the whole questionnaire at once. Wait for
answers rather than inventing project intent or treating silence as approval.

| Stage | Collect | Example next question |
| --- | --- | --- |
| 1. Name | Display name; propose a short name, kebab-case slug and reverse-DNS ID for acceptance or correction | What is the project name? I can propose the technical names from it. |
| 2. Overview | Purpose, target users, main problem, first working user journey and initial scope | Who uses it, and what should they accomplish on the first screen? |
| 3. Screens | Images, URLs, local files or a written screen description; priority screens and what to adopt | Do you have a reference screen, or should we define the first screen in words? |
| 4. Brand | Existing icon/logo source; light/dark treatment; create a simple asset, use a temporary one, or defer; web/native targets | Do you have a brand icon, or should we create a simple one from a direction you choose? |
| 5. Languages | UI default and supported locales; development-document primary language and translation scope; agent conversation language if different | What should the UI and development-document languages be? For example: Korean UI with English available, Korean primary docs. |
| 6. Features | Login, email and OAuth; web/desktop targets and requirements needed for the first journey | Does the first version need login, email or OAuth, and will it run on web or desktop? |

Proposals are suggestions until accepted. A user may explicitly choose “no reference,”
“temporary icon,” “web only,” or another deferral. Record it with its effect instead
of repeatedly blocking intake. If a supplied image/link cannot be accessed, explain
which input is missing and ask for an accessible file or written direction. Never
claim to have inspected a reference that was not read. Do not collect secrets in the
conversation or public files; provider credentials belong in ignored env/secret stores.

Record accepted public answers incrementally in root `PROJECT_BRIEF.md`, in the
chosen document language once known. Tell the developer this file is committed
project documentation; redact private source material or use an approved public
summary. Keep screenshots/source assets in agreed local project paths; record
external references with their purpose. Do not copy third-party logos or screen
assets into the product without permission to use them.

The brief is the resumable source of truth for intent and progress. Include:

- Status: `collecting`, `applying`, `blocked`, or `complete`; current/next stage.
- Accepted name, short name, slug, identifier, overview, audience and first journey.
- Screen references and intended UI scope; branding source, target surfaces and deferrals.
- UI default/supported languages, primary document language and document inventory/scope.
- Feature/target choices, unresolved required inputs and explicit deferrals.
- Execution checklist with affected paths, completed steps, verification evidence and blockers.

Use `project.json` as the executable identity/features source and the brief for
intent and workflow state. Keep overview, references and document/conversation languages out of
`project.json`. UI default language is supported as optional `default_language` (`en` or `ko`). Resolve disagreements with
the developer instead of silently overwriting an existing project's configuration.

## Start initialization

When required answers are collected and optional omissions are explicitly resolved,
show a concise accepted setup and announce **“프로젝트 초기화를 시작합니다.”**
(or its conversation-language equivalent). Start implementation without another
blanket permission question. Ask again only for a genuinely unresolved input or an
action requiring separate authorization. An initialization request does not authorize
production migration, deployment, purchasing assets or external submission.

Before editing product code, inventory all requested surfaces with the audit guide,
identify initializer gaps and record their implementation owners. A generated name/logo
file is not evidence that hardcoded UI/console/document references were handled.

1. **Prepare.** Follow root and applicable domain guides. Initialize the pinned child
   before reading its guides with `make frontend-init`. Set the brief to `applying`,
   review the design and verification plan, and use the required named
   branch. For child source changes use a B4React task branch and PR, merge there
   before updating the parent gitlink. Do not commit source edits on a detached child.
2. **Apply identity.** Run `make init` and `make install` as needed, create/update
   public root `project.json` from the accepted values, and place approved source
   logos under `assets/branding/`. Run `make project-plan`, `make project-init`, then
   `make project-check`. Preserve unrelated env values and configured secrets.
   Follow [project-setup.md](project-setup.md) for schema, asset limits and ownership.
3. **Implement screens.** Build the agreed first journey using the frontend domain,
   page-family and state/performance policies. Compare an existing peer page before
   adapting layout and components to the references. A reference establishes intent;
   it does not replace the host UI rules. Do not stop at recording reference URLs or
   changing the title. Implement backend contracts only when the agreed journey needs
   them, following the backend guide. Do not fabricate working integrations or data.
4. **Finish branding.** Check visible navigation, page/browser title, favicon and
   agreed product surfaces. The existing initializer generates the web brand and
   desktop product identity; favicon and Tauri installer/native icons are separate
   source/generated assets and must be handled explicitly for selected targets.
   Use available asset tooling when generation is requested; if unavailable, ask for
   a source or agreed temporary alternative. Do not mark an unbuilt native package
   or an uncreated asset as verified. Keep original brand sources in the parent;
   ignored child `project.local.json` and `public/project-brand/` are regenerated inputs.
5. **Apply UI language.** Inspect the actual locale initialization, persistence,
   fallback and document language metadata before changing defaults. Ensure a fresh
   browser gets the chosen default, existing explicit user preferences remain valid,
   and retained locales still work. Adding a language field to the brief does not
   change runtime behavior. Change the child's source through its governed workflow
   if the current identity generator cannot express the selection.
6. **Documentation.** Update both README entrypoints. Maintain one copy of each technical
   guide in English unless the developer requests another language for the new project.
   Preserve command names, identifiers, paths and obligations. Check relative links.
7. **Verify and deliver.** Review each accepted item against actual changes. Run root
   `make verify-plan` then `make verify` with branch scope, and follow child/parent
   integration checks. Run browser checks for screen changes, inspect brand surfaces
   and test language defaults in a fresh context and with a saved language choice.
   Verify document links, language navigation and retained governance rules. Record
   selected/omitted checks and evidence in the brief; follow commit/PR
   governance. Report completed items, deferrals and unresolved blockers. Set status
   to `complete` only when the agreed scope, required verification and every applicable
   row of PROJECT_INITIALIZATION_AUDIT.md have evidence or an explicit scoped decision.
   Rerun the old-name inventory and disclose remaining references before completion. A blocked check or inaccessible required asset stays visible.

## Resume or change direction

Read the brief, current manifest, Git diff, child status and recorded check evidence.
Continue from the next incomplete stage; do not repeat accepted questions or blindly
reapply everything. If the developer changes a choice, update the brief and reconcile
only affected outputs, invalidating checks as needed. Never reset unrelated changes,
rotate configured secrets, reset history or delete prior work to restart intake.
For an existing running deployment, resolve resource/migration impact before changing
identity or Compose namespaces; the new-project initializer is not a migration tool.

## Acceptance examples

- **Bare request:** “프로젝트 초기화하기” starts by asking the project name, then
  proceeds through the missing stages. It does not immediately apply template defaults.
- **Prefilled request:** “Acme, a Korean team dashboard; docs in Korean; web only”
  reuses those answers and asks about the missing first journey/references/brand/features.
- **No assets:** An explicit temporary-icon/no-reference choice permits the agreed
  first screen to proceed; the brief records the temporary asset and its surfaces.
- **Korean docs:** Verify active root/domain instructions and their linked inventory,
  not just a `language: ko` note. Commands and governance requirements remain intact.
- **Interrupted run:** Read `PROJECT_BRIEF.md`, inspect what was actually applied,
  then resume without overwriting completed or unrelated work.
- **Explain/change flow:** “How is init triggered?” or “add an initialization flow”
  explains/edits this procedure without collecting a real project name or applying it.

A rehearsal must verify the original source/env/pin remain unchanged. For rollback, follow the recorded pre-application snapshot; never guess which ignored generated files were pre-existing.

## Initialization coverage and completion audit

Use this checklist with [onboarding](#agent-led-project-initialization), before applying changes
and again before claiming completion. In the actual target project, create
`PROJECT_INITIALIZATION_AUDIT.md` with the rows below. This file is a procedure/template,
not evidence that any project has passed. The agent must fill evidence from actual tools.

## Target and rollback record

Record actual initialization versus trigger rehearsal, absolute target path, parent
and child remotes/branches/pins, initial dirty files, accepted public configuration,
and the input/output inventory. Rehearsals use an independent disposable clone with
its own Git configuration, example env files and pinned child; never copy credentials,
change upstream env, or push from that clone. A worktree shares Git configuration,
so it alone is not sufficient isolation for hook-install experiments.

For real setup, capture existence, bytes and modes of files that will be replaced,
including ignored generated config/assets, before `make init` or any generator.
Keep private backups ignored and never print secret content. Record new paths to
remove on rollback; distinguish existing generated outputs from newly created ones.
Recover authored files and private env exactly. Regenerate derived builds if their
original bytes were not captured, and state that this is regeneration, not byte identity.

## Required surface inventory

Give every row: actual paths/owners, requested result, implementation path, status,
verification command or visual artifact, and remaining findings. Allowed completion
states are **verified**, **not applicable (reason)**, or **explicitly deferred (decision
and impact)**. Missing rows, planned-only evidence and unresolved required items block
completion. Do not use a filled checkbox as proof that rendering was checked.

| Surface | Required inspection and evidence |
| --- | --- |
| Shared brand | Navbar, sidebar, public/auth shell, responsive and light/dark marks; inspect actual image requests, not only generated filenames. |
| Secondary UI | Showcase/avatar samples, dialogs, image viewer titles, notifications/toasts and empty/loading/error screens with hardcoded brands. |
| Browser identity | Actual title, favicon request/response, HTML lang, sharing/OG/Twitter metadata; web manifest/apple-touch icons if present. |
| Brand assets | Light/dark fallbacks, SVG text, raster images, preview screenshots, README screenshots and embedded logos; inspect images visually. |
| UI language | Fresh browser with a different OS locale, retained English/Korean switch and saved preference after reload; scoped storage and fallback. |
| Backend identity | APP_NAME/API title, public generated identity and configured email/service names; inspect public values without exposing private env. |
| Console | Interactive/plain/redirected startup, ASCII art/tagline, shutdown farewell and failure paths; old logos can survive a renamed log prefix. |
| Messages | Welcome inbox records and localized rendering, auth/lifecycle email brand paths; no real email/provider call for a branding test. |
| Documents | Active root/domain/setup/verification/deploy guides, linked first-party docs, image captions and service-name examples. |
| Document language | Actual body text and navigation, incomplete translated sections and relative links/anchors; preserve executable commands and governance. |
| Commit/PR language | User-selected title/body language, while preserving Conventional Commit types, PR tags and required machine section names. |
| Public introduction | Default-only /about/discovery pages must not advertise the upstream product as the configured service. |
| Desktop | Product/window names and installer/native icons only for selected targets; web-only must record a scoped reason. |
| Technical identity | Distinguish runtime display names from module/package IDs, storage keys, event names, Stripe metadata and contract namespaces. |
| Origin/history | Preserve legitimate upstream URLs, licenses, and source provenance; explain each retained reference category. |
| Feature/runtime scope | Login/email/OAuth, restart/build requirements, configured provider dependencies and explicit deferrals. |

## Inventory before implementation

Search the actual project, not a remembered list of two branding keys. Search current
and prior names, abbreviations, slugs, browser titles and logo filenames. For example:

```sh
rg -n -i 'b4a|blueprint4agent|blueprint4fastapi|b4fastapi|b4react' src/backend src/frontend/src src/frontend/public notes README.md AGENTS.md project-setup.md DEPLOY.md
rg --files assets/branding src/frontend/public notes/assets
```

Also inspect the HTML/build generators and ignored generated branding inputs. Do not
scan private env values into public reports. Text searches do not inspect PNG/WebP
pixels; identify and open relevant images separately. Source fallback strings and
upstream URLs can remain valid: record their role and prove that an active configured
surface uses its override. Do not rename compatibility keys or rewrite source URLs
just to make a search empty. A visibly rendered old logo is not provenance merely
because its filename belongs to the template.

List mismatches between the current initializer's owned fields and the requested
surfaces before editing. Existing `readProjectConfig()` / `__PROJECT_BRAND__` and
backend settings are the preferred owners. No project config means existing defaults;
configured values override the corresponding public surfaces. Do not introduce a
second global config or read a parent's files from the independent frontend.
Unsupported choices require implementation in the actual downstream target and its
governed child repository, or an explicit unresolved item; do not quietly claim that
writing the brief applies them. A rehearsal does not authorize fixes in upstream.

## Completion gate

After implementation settles, rerun the inventory and classify every remaining
finding as a verified fallback, legitimate technical/origin reference, explicit
scope exclusion, or unresolved defect. Keep paths/line numbers and evidence. Original
screenshots may remain only as an explicit decision with their original-template
status visible; changing their alt text to the new brand is not rebranding the image.
A name in a document is not the same as an executed console or browser observation.

Before broad verification, finish the surface inventory and a focused smoke check;
do not repeatedly launch the full suite while still discovering obvious missing
surfaces. Then use root `make verify-plan` / `make verify` without manually narrowing
shared or unknown impact. Record executed versus merely planned commands, changed
implementations versus unchanged consumers, reasons for broader checks, receipt reuse,
failures and final results. Unchanged code can still need regression tests after
shared i18n/config changes. Do not call every broad check redundant or silently skip it.
Verification-cache improvements belong in their own task, not the initialization PR.

Required acceptance scenarios:

- No project config: original branding, fallback assets and browser-language behavior.
- Configured name and logos: all applicable surfaces use the override in both themes.
- Identical name/short_name and localized names: assertions target the intended surface,
  rather than assuming the visible text occurs only once.
- Korean default in an English browser: fresh entry is Korean; explicit English choice
  survives reload. Tests selecting English must not mask the fresh-default test.
- Missing dark logo and optional settings: intentional fallback, not a mixed old/new brand.
- Configured project: default-only public introduction remains excluded; assert this
  alternative behavior instead of skipping the test or expecting the template page.
- Resume: inventory applied outputs; keep accepted answers and unrelated changes.
- Rehearsal/rollback: source, env and pinned child of the original workspace remain intact.

Set the brief to complete only when the accepted scope and this gate are satisfied.
Report explicit deferrals and remaining references. This is an agent execution
obligation supported by tests; the document itself is not an automated visual guarantee.
