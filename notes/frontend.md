# Frontend integration

B4React owns the UI, tests and implementation guides. Start with the pinned
[README](../src/frontend/README.md), [engineering guide](../src/frontend/FRONTEND.md)
and [test guide](../src/frontend/TEST.md). For changing the pin, see [development](development.md).

## Service layouts

The pinned frontend supports `sidebar` (default), `topnav`, and `focused` (minimal).
Set backend `APP_LAYOUT` to choose the deployment default; `/config.app_layout`
exposes it to the frontend. Recreate the deployed container after an environment
change and reload the browser; the same image supports all three layouts.
`src/frontend/src/service.config.ts` is only a fallback for older/unavailable providers
or invalid remote values. Only server `APP_MODE=development` exposes Settings → Appearance →
Layout as a browser-local preview; production ignores saved previews. Settings/admin
submenus use a boxed contextual column outside the global header when no sidebar is
present. See [English](../src/frontend/notes/layout-modes.md) and
[한국어](../src/frontend/notes/ko/layout-modes.md). No Docker build argument or
frontend rebuild is needed to change the deployment layout.

## Home landing

The home route uses a dedicated landing composition: a responsive introduction and
real demo screenshot preview, feature cards, workflow/use-case sections, persistent section links and grouped
account shortcuts. The selected service layout and auth/role filtering still apply.
The generic MainPageTemplate remains available for settings-style menu pages.
See the child [page-family rules](../src/frontend/notes/page-families.md#home-landing)
and [home/template guide](../src/frontend/notes/main-page-template.md). No new API,
external asset host or deployment variable is required; /about/ remains static.

Topnav and minimal layouts center plain section links in the header; sidebar retains a capsule. Preview images crossfade every six seconds with a visible progress line, including while hovered or focused. Explicit pause, enlargement, offscreen/hidden state and reduced motion suspend rotation. The footer surface spans the main width.

## Guided prompt builder

The pinned frontend exposes **Prompt builder** immediately after Home in all three
layouts, including production. `/prompt-builder` is available to guests and members
under the existing configuration/readiness gates; no backend endpoint or environment
switch is added.

The central capsule opens a feature/project chooser. Both paths ask for a feature name
and multiple implementation areas and elements, then capabilities/RBAC and delivery in four questions,
review and localized Markdown output with copy/download. This is a client-side template
builder: it performs no AI call, repository scan, remote write or deployment. Answers
remain in page memory and reset on leaving/reloading.

See the child [usage and verification guide](../src/frontend/notes/prompt-builder.md).
Frontend source and tests are owned by B4React; the parent pins its merged revision
and verifies contracts, packaging and branding. Publish through the normal frontend
image build/deploy workflow; production availability is not a claim of live deployment.

## Optional WebSocket provider

`src/frontend/src/hooks/realtime/websocket/WebSocketProvider.tsx` is an opt-in transport template. It is not mounted in App and opens no connection by default. Notifications and support still use the existing SSE endpoint. This change does not add a server WebSocket route, authentication protocol, subscription protocol or message schema.

Wrap only the feature that needs a socket. Supply `enabled`, an account/session-specific `sessionKey`, a stable `useCallback` connection factory and an optional `onMessage`. `useWebSocket()` exposes status, `send(string): boolean` and `reconnect()`. A failed send returns false and is never silently queued/replayed.
