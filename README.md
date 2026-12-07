# cc-tmux-api

HQ for native Remote Control, loaded Codex threads and existing [Claude Code](https://code.claude.com) tmux sessions: discover,
read conversations, answer questions, and operate unattended workers and routines.
Run the same application on each machine. Configured HQ peers aggregate downstream
sessions and forward reads and guarded writes through a cascade to the owning
node. Local and SSH probes remain available for hosts without an HQ peer.

The current design replaces the old HQ with this application, embedded in the
same process where domain routes are needed, rather than adding a permanent
mobile daemon. The runtime has **no app pairing token**; the public homelab
hostname is protected by Traefik's shared Authentik middleware. Private HQ peers still communicate
without app tokens. HQ serves HTTP on explicit interfaces; no Serve or Funnel
is part of the plan.
See [the current handoff](docs/devlog/claude_20261008-federated-hq-lifecycle.md)
for source/test evidence and limits. Domain logic belongs in apps **on top**.

The parent has verified 0.4.2 activation of all VM owners and the persistent generic
Mac HQ with matching runtime package bytes, replacing its preview. Root HTTP peer
reads, real-browser lifecycle checks, and review-card visual verification passed.
The fresh owned remote menu batch passed all nine actions and native completion;
earlier two-relay cascade checks also passed. Exact build, listener, process and state
ownership is recorded in the [current deployment report](docs/devlog/claude_20261008-federated-hq-lifecycle.md#verified-deployment-current-state).
The persistent homelab aggregator connects directly to all four
peers, including the now-local-only Mac HQ. Public HTTPS deployment and current
verification are tracked in [the ftower deployment log](docs/devlog/claude_20261008-ftower-deployment.md).
Its earlier authentication state is superseded by the live Authentik route,
verified on 2026-10-18; see [the native transport devlog](docs/devlog/claude_20261018-native-remote-control.md).

## Run

```bash
brew install uv tmux        # prerequisites (plus Claude Code, signed in)
uvx git+https://github.com/FarisHijazi/cc-tmux-api
```

That starts the server on `http://127.0.0.1:8377`. Open it in a browser for a
HQ dashboard. Sessions groups existing Claude panes by host or directory, with
search, attention filtering, conversation/terminal views, and guarded controls.
Workers and Routines retain the unattended workflow described below;
`#w-<session>` opens a worker card. Fleet links use `/#session=<encoded-id>`.
This checkout is version 0.7.0; the upstream `uvx` command
above uses the published repository, not necessarily this checkout.

For Anthropic-hosted `claude.ai/code/session_…` links per worker, enable remote
control by default: inside any Claude Code session run `/config` and set
**"Enable Remote Control for all sessions"** to `true`.

## Native Remote Control

HQ can serve Claude Code's native interactive Remote Control protocol. Messages,
questions, tool approvals and interrupts then use structured events rather than
terminal captures or key presses. The same session UI, fleet routing and action
guards serve both transports. Existing sessions remain on their original path.

Set `CC_TMUX_NATIVE_TOKEN` to a private random secret of at least 32 characters
in HQ's private config. Put that same secret in a mode-600 file for the
[`claude-account-router`](https://github.com/FarisHijazi/claude-code-with-codex)
launcher. With the matching launcher version installed:

```sh
claude-account-router --start-router \
  --remote-control-backend http://127.0.0.1:8389 \
  --remote-control-key-file /path/to/private/native-key -- \
  --model gpt-5.6-sol
```

This starts real interactive Claude with a session-scoped proxy and isolated
login configuration. Only sessions registered through that proxy go to HQ;
Anthropic OAuth credentials are removed before forwarding to HQ. Native worker
credentials are generated per session. The launch secret is separate from
optional browser pairing and from any Anthropic credential. Use HTTPS or an
existing SSH tunnel for a remote HQ; plaintext launcher origins are loopback-only.

These sessions appear in **HQ**. They also appear on claude.ai and in the Claude
app when the upstream mirror below is configured; otherwise the claude.ai URL the
CLI prints does not point to the self-hosted session.
Full native login requirements still apply. This does not attach to an already
running Claude process: launch or resume it through the configured proxy.

`CC_TMUX_NATIVE_ONLY=1` disables terminal/SSH/peer discovery for a native-only node.
Otherwise native and existing fleet sessions coexist. Native sessions have no
terminal tab or keyboard emulation. Pending questions have structured answers;
permissions offer allow/deny, without changing persistent permission rules.
Disconnects are unreachable; only explicit archive confirms an end. Protocol
state is private under `CC_TMUX_STATE_DIR/native`; lifecycle summaries continue
to belong to the shared session-history store.

See [protocol research, tests and deployment evidence](docs/devlog/claude_20261018-native-remote-control.md).

### Observing interactive native sessions

`GET /api/sessions/{opaque-fleet-id}/events?after={cursor}&wait=20` reads the
existing native owner's observation stream through the same browser authentication,
exact fleet identity, peer routing and cascade checks as session detail. It returns
`{session_id, events, cursor, reset}`. Each event has `{cursor, source, kind, data}`
and may have `id`; `source` is `native` or `mod`. Native events are the original
validated worker payloads. Mod events are passive observations, never native input.
Other transports reject observation rather than starting or resuming a session.

Without `after`, the response is the retained tail, **not complete history**.
Use session detail for the conversation. Supply the returned opaque cursor to
read only later events; `wait` accepts zero through 20 seconds and waits only
when that cursor is current. An expired cursor returns HTTP 200 with no events,
`reset: true`, `gap: {reason: "expired"}` and the current cursor. A cursor from
another stream or ahead of this one instead reports `reason: "reset"`. Clients
must surface that gap and deliberately choose where to continue. Malformed cursors
return 400; unsupported transports return 409. Reads never touch liveness,
revisions, commands, permissions or transcripts.
Each HQ admits at most 32 concurrent observation requests on a dedicated executor;
excess reads receive 503. Waiting observers cannot consume native ingestion or
control executor slots. Cancelling a request leaves its slot reserved until the
underlying bounded wait finishes, including a forwarded peer read.

The observation tail and Mod receipts persist in the existing native owner.
Its `native/native-remote.sqlite3` database stores native session payloads and their
observation/receipt payloads in two tables within one transaction owner. Each mutation
commits only the changed session with SQLite `synchronous=FULL`; passive Mod batches
write only observation/receipt data. Binding or rotating the conversation commits both
tables atomically. This avoids rewriting retained history for each observation. The database
and transaction journal are private (0600). On first startup, HQ imports the old
`native-remote.json` into a temporary database and atomically publishes the complete
database. Every record, credential hash, epoch, command, cursor and receipt is retained.
Later startups use only SQLite; an invalid database or unknown schema refuses startup
instead of loading stale JSON. The legacy file remains an unchanged migration snapshot.
Back up the current database with SQLite's backup API. Before downgrading to a JSON-only
release, stop this HQ owner and export **current** SQLite records into the version-1
JSON envelope, merging each session with its matching observation/receipt row;
never point the old release at the obsolete migration snapshot.
Keep the exported JSON private and preserve the original snapshot separately.
Each session retains at most 1,024 observations and 1 MiB of event data. An
individual native event over 64 KiB becomes a `gap` event with
`data: {reason: "event_too_large", kind: ...}`; unrepresentable JSON instead reports
`reason: "invalid_json"`, and an empty native kind reports `reason: "invalid_kind"`.
The native transcript owner still processes the original
event normally. Polling readers wake only after the
database transaction commits. A failed native event save restores the prior
state so retrying cannot lose an event behind an uncommitted duplicate receipt.

The optional plugin publisher sends `POST /v1/code/sessions/mod-events` with the
existing `x-hq-native-key` launch credential and
`{version: 1, claude_session_id, events: [{id, kind, data}]}`. The exact canonical
Claude UUID must match one existing unarchived native session: absent is 404,
ambiguous is 409. This endpoint cannot register a session, mark it alive, insert
messages or queue controls. Ordinary observations do not change native revisions.
Accepted kinds are
`prompt.submit`, `turn.start`, `turn.step`, `turn.complete`, `tool.call`,
`tool.result`, `session.append`, `session.end` and `gap`.

Current Claude Remote Control replaces its local conversation UUID with the
`cse_` bridge ID on native events. An authenticated publisher may include
`native_session_id` with its exact existing bridge ID to bind that session to
`claude_session_id`. The publisher must obtain both from its own CLI identity
record, never infer them from a title, directory or other session. Initial binding
accepts only an unset identity or that session's bridge placeholder. Changing an
existing UUID also requires `previous_claude_session_id` to equal the current UUID
and a fresh producer. A previously accepted producer cannot rebind an owner or be
reused for a different conversation. Duplicate current owners, stale bindings and
conflicting UUIDs return 409. Unknown or archived explicit owners return 404.
Binding and event acceptance share one atomic save; a failed batch changes neither.
Rotating an existing canonical UUID also advances the native revision and action
floor atomically, so commands inspected under the previous conversation fail.
That same transition clears the old conversation's cached messages, partial text,
pending approval cards, model/mode response bookkeeping and context/task summary.
New detail reads cannot label old cached history with the new UUID. Native
transcript files, connection state, queued commands, delivery acknowledgments,
deduplication receipts and the bounded observer tail remain intact.
Initial bridge-to-UUID binding, repeated bindings and later observations leave
that floor and current cached history unchanged. Native init carrying an actual
changed UUID uses the same transition before ingesting the new conversation's
events; its ordinary bridge placeholder never changes identity.
Repeated native init events carrying the bridge placeholder cannot erase the UUID.
Without these optional fields, existing unique-UUID resolution remains supported.

An event ID is a fresh producer UUID, a colon and a consecutive positive sequence
starting at one. Retry an uncertain HTTP acknowledgment with the identical batch.
The receipt includes the matched `claude_session_id`, native `session_id`, current
cursor and per-event `{id, duplicate, cursor}` results. Conflicting IDs or skipped
sequences return 409 without partially accepting a batch. The owner remembers
each producer's sequence and its latest 128 payload receipts; an older retry
returns 409 instead of being appended again. There are at most 32 producers per
native session; reaching that bound is an explicit conflict, not silent eviction.
Batches allow 128 events and 256 KiB; individual Mod events must fit below 64 KiB
including observer framing. JSON nesting is limited to 32 levels, with finite
JSON values only. The credential and payloads belong in private runtime storage.

### Existing Codex sessions

HQ detects the existing local Codex app-server control socket at
`$CODEX_HOME/app-server-control/app-server-control.sock` (default `~/.codex`).
`CC_TMUX_CODEX_SOCKET` selects an existing socket; `CC_TMUX_CODEX=0` disables this
source. Each existing HQ owner discovers its own currently loaded thread UUIDs
and federates them through the same peer routes. No new Codex daemon, terminal
scanner or history writer is started. A thread missing from discovery remains
unreachable in the lifecycle census, not proof that its conversation ended.
An explicit detail read can retrieve persisted history for its exact canonical
UUID when the reachable owner confirms `notLoaded`. This archive view returns
`read_only: true`, `lifecycle: ended`, `alive: false`, and `online: true`, with all
controls disabled; it never resumes the thread or adds it to live discovery.
Owner/read failures remain errors, never successful empty history.

The adapter connects through the official app-server WebSocket protocol and
rejoins an independently verified loaded UUID without changing its model,
directory, sandbox or approval policy. Native history keeps source message IDs
and is bounded to 400 messages / 2 MB; `history_truncated` reports the bound.
Send, steer, interrupt and one-time command/file/permission approvals or questions
use the existing fleet locks, revisions and receipts. Unknown dialogs remain in
the original client, and uncertain delivery is never automatically repeated.
Capabilities from the existing thread control the available HQ actions.

Fleet is a discovery and connection layer. Session summaries and detail responses
identify the native provider (`claude` or `codex`) separately from the transport
(`tmux`, `native`, or `codex`). Clients must retain that distinction and use the
owner's capabilities; transport names are not model providers.

Codex sessions also flow through the same cc-proxy MCP and ACP integrations;
they require no separate connector or T3 provider configuration. Deployment and
compatibility evidence is recorded in `docs/devlog/claude_20261116-codex-fleet.md`.

### Mirroring native sessions to claude.ai

HQ can also register each native session with Anthropic's own Remote Control,
so claude.ai/code and the Claude app list and steer it while HQ stays the CLI's
only bridge. If Anthropic's relay fails, HQ keeps working; the mirror retries in
the background and never delays the CLI.

| Variable | Meaning |
|---|---|
| `CC_TMUX_RC_UPSTREAM_PROXY` | Account proxy URL, for example `http://127.0.0.1:18790`. Setting it enables the mirror. |
| `CC_TMUX_RC_UPSTREAM_CA` | CA bundle that signs the proxy's TLS interception (optional). |
| `CC_TMUX_RC_UPSTREAM_ACCOUNT` | Launcher account that owns the mirrored sessions (default `personal`). |

The mirror holds no Anthropic credential. It sends the launcher placeholder
`Bearer proxy-account-<account>` with `x-hq-mirror: 1` through the proxy, which
substitutes the real token and lets those requests reach Anthropic instead of
routing `/v1/code/sessions` back to HQ. Worker calls use the per-session worker
token Anthropic returns, which is kept in memory only.

Per session the mirror does what the real CLI does: create and bridge the
session, `PUT /worker` state, forward every event batch the CLI posts (and
messages typed in HQ), heartbeat while the CLI is live, and read the worker
event stream. Events from claude.ai or the app enter HQ's command queue as if
HQ's UI had sent them; the CLI's delivery acknowledgements are reported back
under Anthropic's event ids. 401/409 re-bridge; any other refused item (4xx) is
dropped with a log line so later items still go; stream drops reconnect with
backoff from the last sequence number, which is persisted with the session.
Answering a permission prompt in HQ withdraws it on claude.ai and the app. If an
outdated account proxy routes the mirror's own registration back to HQ, HQ
answers 508 instead of creating a session, so update the proxy before enabling
the mirror.
Local archive archives upstream; an upstream end stops mirroring but keeps the
HQ session. A session whose CLI is silent for 10 minutes pauses mirroring until
the CLI calls again, which is also how mirroring resumes after an HQ restart.

Sessions launched with the launcher's private flag arrive with `x-hq-private: 1`
and are never mirrored. Session rows carry `private` and
`upstream: {session_url, status}`; the session bar links to claude.ai or shows
"Private".

### Native computer use

HQ supports the native computer-use app-approval dialog: select apps and any
requested clipboard/key access, or cancel without granting new access. Existing
session approvals remain in force. Missing macOS permissions are shown with a
retry action; the browser cannot grant operating-system permissions.

Anthropic currently requires an interactive macOS session with a full Pro/Max
claude.ai login. Enable the built-in `computer-use` server through `/mcp` in the
isolated CLI session. Team/Enterprise plans are not eligible. Accessibility and
Screen Recording permissions must be granted on the Mac hosting Claude.
See [Anthropic's requirements](https://code.claude.com/docs/en/computer-use).

This adds approval transport; HQ's transcript remains text-only and does not
display computer-use screenshots. The existing inference proxy handles image
tool results for models that support them. Actual desktop interaction still
requires an eligible account and OS permissions; protocol/UI tests alone do not
establish that it works on a particular machine. See
[computer-use validation](docs/devlog/claude_20261018-native-computer-use.md).

## MCP server (talk to every session from Claude)

`cc-tmux-mcp` is a stdio MCP server over any HQ's HTTP API, so one Claude Code session can list, read and
message every session that HQ federates (all VMs when pointed at the aggregator). Tools: `list_nodes`,
`list_sessions`, `read_session`, `send_message`, `choose_option`, `respond_native_request`, `interrupt`,
`remote_control_health`. Writes go through the HQ's normal guarded `/action` path.
`read_session` includes the revision and native request. Pass that observed revision when selecting a
tmux option or answering a native request; changed questions fail without retry. Action results include
the HQ receipt: `queued` means accepted for delivery, not acknowledged by the worker. Uncertain delivery
must never be retried. `list_nodes` exposes unreachable sources even when they have no live sessions.

```bash
claude mcp add -s user claude-sessions \
  -e CC_TMUX_HQ_URL=http://<aggregator>:8389 -e CC_TMUX_HQ_TOKEN_FILE=~/.config/cc-tmux-api/hub-token \
  -- uvx --from 'cc-tmux-api[mcp] @ git+https://github.com/FarisHijazi/cc-tmux-api' cc-tmux-mcp
```

`CC_TMUX_HQ_TOKEN` (or `_FILE`) is the HQ's `CC_TMUX_TOKEN`, sent as a bearer token; omit it for a local
token-less node. The aggregator must bind an address the caller can reach (`CC_TMUX_BIND`, `CC_TMUX_ALLOWED_HOSTS`).


**Public, for claude.ai connectors.** `cc-tmux-mcp --http --host <addr> --port 8392` serves streamable HTTP at
`/mcp`. Every request needs a bearer token: either `CC_TMUX_MCP_TOKEN` (or `_FILE`, for Claude Code clients) or an
OIDC JWT access token from `CC_TMUX_MCP_OIDC_ISSUER` with audience `CC_TMUX_MCP_OIDC_CLIENT_ID` **and** an email in
`CC_TMUX_MCP_ALLOWED_EMAILS`. It refuses to start with neither. `CC_TMUX_MCP_PUBLIC_URL` sets the resource URL served in
`/.well-known/oauth-protected-resource/mcp`. Route only the exact MCP and discovery paths through
cc-proxy's relay; the MCP validates its bearer token instead of using browser forward-auth.
In claude.ai, add a custom connector with the `/mcp` URL and the issuer's public client id.
The protected-resource metadata advertises `openid email profile offline_access` for owner identity and
refresh tokens. JWTs require expiry, subject, issuer and audience. A cc-proxy dashboard started with
`--mcp-upstream` can publish this same adapter on its existing listener; configure
`CC_TMUX_MCP_PUBLIC_URL` to that externally visible origin. Keep dashboard/API routes behind browser SSO;
only the exact MCP/metadata paths use the adapter's Authentik bearer validation.
The root `/.well-known/oauth-authorization-server` route redirects to the fixed issuer's OIDC
metadata for clients using same-origin authorization discovery. Discovery metadata is public.

## Remote Control watchdog

`cc-rc-watchdog` (a systemd user timer every 5 min) keeps Remote Control connected on every interactive Claude Code
session in this machine's tmux, in every profile (`~/.claude`, `$CLAUDE_CONFIG_DIR`, launcher-routed accounts). It reads
`<profile>/sessions/<pid>.json` (tmux pane, `status`, `bridgeSessionId`) and asks the HQ (`CC_TMUX_HQ_URL`/`_TOKEN_FILE`,
as for the MCP) whether each bridge is alive, online and mirrored; with the HQ unreachable it only connects sessions
that have no bridge. A session unhealthy on two checks 30 s apart is repaired:

- no bridge: `/rc` twice. The first connects; the second opens the CLI's Remote Control dialog, answered with
  **Continue**, which leaves a connected bridge untouched (measured on 2.1.329).
- stale bridge: `/rc`, **Disconnect this session**, then the same double `/rc`, which registers a new bridge id.

It types only into an idle session whose prompt is empty (a dim placeholder counts as empty): a draft, an open menu
(AskUserQuestion, permission prompt, any `Enter to select`/`Esc to cancel` footer) or a busy turn is skipped and retried
next run. A pane whose window got client input in the last 120 s (`#{client_activity}`) is skipped as in use. Bridges
straight to Anthropic (non-hex ids) are not judged. A process where a typed repair failed is not retried (listed in
`~/.local/state/cc-rc-watchdog/gave-up.json` until it exits).

```text
cc-rc-watchdog --now --dry-run      every session, what it would do and why it would skip
cc-rc-watchdog --now                repair now on this host and every $CC_RC_WATCHDOG_PEERS ssh alias
  --close-menus                     Escape an open menu in a waiting (never busy) session, repair, then type
                                    "sorry i skipped the menu by accident, could you show me the menu options again"
  --renew-names                     also reconnect healthy sessions, so the app shows each one's current title
  --active-seconds N | --force      in-use window (0 disables) | type into in-use panes too
```

Deployment reads one env file, `~/.config/cc-rc-watchdog/env`, shared by the timer and peer runs
(`set -a; . ~/.config/cc-rc-watchdog/env` over ssh): `CC_RC_WATCHDOG_FROM` (the uvx `--from` spec pinning the
release), the HQ or MCP variables above, `TMUX_TMPDIR`, and optionally `CC_RC_WATCHDOG_PEERS`. The unit is
`EnvironmentFile=%h/.config/cc-rc-watchdog/env` with
`ExecStart=%h/.local/bin/uvx --from ${CC_RC_WATCHDOG_FROM} cc-rc-watchdog`.

Remote Control names a session only when its bridge registers: the conversation title if there is one, else
`<prefix>-<two words>` (`--remote-control-session-name-prefix`, default the hostname). Neither `/rename` nor a later
auto title changes a live bridge's name, so `--renew-names` (a reconnect) is how a new name reaches the app.

## Worker API

```text
GET  /api/workers                  -> {"workers": [...], "others": [...], "routines": [...]}
POST /api/workers/action           {"action": "spawn", "title": "...", "prompt": "...", "workdir": "..."?}
                                   {"action": "send", "session": "...", "text": "...", "session_id": "...", "revision": "...", "request_id": "..."}
                                   {"action": "kill",  "session": "..."}
POST /api/routines/action          {"action": "run" | "toggle", "name": "...", "enabled": bool?}
POST /api/oneshot                  {"prompt": "...", "timeout": 300?} -> {"ok", "output"}
```

Each worker in the list carries: `session` (tmux name), `title`, `status`
(`working | waiting | idle | done | unknown`), `tail` (recent pane output),
`web_url` (claude.ai link once the remote-control bridge connects),
`jsonl_age_s` (seconds since the session's event log last grew — ground truth
for "actually doing something"), `kind` (`task` by default; spawn accepts a
`kind` so disposable periodic workers can be tagged and later reaped via the
library's `reap_stale(kind, max_age_hours)`), `claude_session_id`, `workdir`,
`age_s`, `attached`, and `control` (`{session_id, revision}` when a local Claude
target is discoverable, otherwise null).

### Migrating worker sends to 0.4.0

Worker sends are intentionally incompatible with clients that provide only a
tmux session name and text. Fetch `GET /api/workers` and use that worker's
`control.session_id` and `control.revision`, alongside its `session`, the `text`,
and a new `request_id` for the intended action. Use the same request-ID convention
as the [mobile action API](#mobile-api). When `control` is null, disable sending
and refresh; do not fall back to targeting the tmux name.

Missing identity/revision/request-ID fields now return HTTP 400. The route checks
the discovered target against the local worker registry and session name, then
uses the fleet's guarded send path. Changed ownership/identity or stale revisions
return 409. These checks prevent typing into an exited worker's shell or a reused
session. On uncertainty, refresh and inspect rather than automatically resending.
See [server.py](src/cc_tmux_api/server.py) for the implemented migration boundary.

## How it works

- **tmux is the live registry** — a worker is any session named `hq-*`
  (configurable). Spawn is *shell-first*: the session starts as a plain shell
  and the `claude` command is typed in with `; exit`. When Claude exits, the shell
  exits and its tmux session closes. Conversation history remains in Claude's
  session JSONL; do not rely on a surviving worker pane for review.
- **Unattended by construction** — workers run with
  `--dangerously-skip-permissions`, the question tool disabled, and a system
  prompt forbidding "shall I proceed?" stalls.
- **Status** = pane-text classification (vendored from
  [amux](https://github.com/mixpeek/amux)) upgraded by session-jsonl
  freshness: a jsonl appended <60s ago means mid-turn work even when the pane
  shows only scrolling tool output.
- **Reboot revival** — every spawn writes
  `$BCE_WORKSPACE_DIR/workspace/<session-uuid>/meta.json`; on startup,
  non-tombstoned sessions <5 days old are revived with `claude --resume` under
  the **same tmux name** (same claude.ai URL), and loop watchers get a
  `continue` nudge. Workers tombstone themselves with a `.done` file when
  truly finished (kill does it too); tombstones are GC'd after 14 days.

## Routines (scheduled workers)

Set `CC_TMUX_ROUTINES_DIR` to a directory of markdown files and the server
grows a scheduler (unset = the feature is dormant). One routine = one `.md`
file — frontmatter is the schedule, the body is the worker prompt:

```markdown
---
title: Nightly triage
every: daily@07:00          # or: 30m / 2h
days: sun,mon,tue,wed,thu   # optional
enabled: true
workdir: /path/for/worker   # optional
resident: true              # optional, see below
---
<prompt given to the spawned worker>
```

A 60s tick spawns whatever is due (`kind: routine`). It skips a previous run whose
worker status is not `done`; a leftover finished run is cleared before respawning
so an old shell cannot block the next scheduled run. It also reaps routine workers older than
`CC_TMUX_ROUTINE_REAP_HOURS`. The files are the source of truth — the UI
toggle rewrites the `enabled:` line; the only state is last-run per routine in
`<dir>/.state.json`.

### Resident workers (`resident: true`, `workers.submit`)

A resident is ONE long-lived claude per job type (`kind: resident`) that is handed
job after job instead of a fresh claude per job. `workers.submit(title, prompt,
workdir=None, overflow_title=None)` types the job into the idle resident titled
`title` (the prompt goes through a file, prefixed `NEW JOB (independent of earlier
jobs):`). A busy resident never queues: the job goes to a one-off task worker titled
`overflow_title`. With no live resident, a finished one, or an idle one created
before the daily restart boundary (`CC_TMUX_RESIDENT_RESTART_AT`, box-local), a
fresh resident is spawned. A resident routine is submitted the same way and is
skipped while its resident is busy. Residents are not reaped by
`CC_TMUX_ROUTINE_REAP_HOURS` and not revived after a reboot (the next job spawns
one). They start with Claude Code's `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, so they
compact themselves past `CC_TMUX_RESIDENT_COMPACT_WINDOW` tokens.

## Embedding (build your app on top)

```python
from cc_tmux_api.server import create_app

app = create_app()               # full HQ API + UI at /
app.include_router(my_router)    # layer your domain routes/pages over it
```

One process serves the configured listeners: your app gets workers, routines, and the UI for free
and stays free of tmux/claude plumbing. `cc_tmux_api.workers.oneshot(prompt)`
runs a headless one-shot (`claude -p`) when you need output, not a session.

For an importable `main.py` defining `app`, use the same configuration path:

```bash
uv run cc-tmux-api --config /path/to/private-config.json --app main:app
```

Configuration loads first; `--app` then imports the wrapper module before the
CLI imports `server`. The wrapper can establish routine/workdir/worker defaults
before those modules read their import-time configuration. The CLI serves that app
on its configured sockets in one process. During deployment, replace the old HQ
process so each worker registry has one revival/scheduler owner. Deployment status
and build-specific verification are recorded in the
[handoff devlog](docs/devlog/claude_20261008-federated-hq-lifecycle.md).

## Configuration (env vars)

| Var | Default | Meaning |
|---|---|---|
| `BCE_WORKSPACE_DIR` | `~/.basecamp-enhancer` | Base dir; the per-session registry lives in `$BASE/workspace/<uuid>/` |
| `CC_TMUX_PORT` | `8377` | Default HTTP port for bind entries without an explicit port |
| `CC_TMUX_BIND` | `127.0.0.1` | Comma-separated addresses or `host:port` endpoints; use `[IPv6]:port` for IPv6 with a port. One process serves all listeners; select explicit interfaces |
| `CC_TMUX_ALLOWED_HOSTS` | unset | Additional comma-separated request hostnames/IPs without scheme or port; loopback names are already allowed |
| `CC_TMUX_PREFIX` | `hq-` | tmux session-name prefix that marks a worker |
| `CC_TMUX_WORKDIR` | `$HOME` | Default working directory for spawned workers |
| `CC_TMUX_CLAUDE_CMD` | `claude` | Command that starts claude for workers and `oneshot`, flags appended after it. For a launcher that takes claude's args after `--`, include it: `claude-accounts --` |
| `CC_TMUX_ROUTINES_DIR` | unset | Directory of routine `.md` files; unset disables scheduling |
| `CC_TMUX_ROUTINE_REAP_HOURS` | `12` | Kill routine-kind workers older than this |
| `CC_TMUX_RESIDENT_RESTART_AT` | `07:00` | Box-local time after which a resident is replaced on its next job, once a day |
| `CC_TMUX_RESIDENT_COMPACT_WINDOW` | `200000` | Tokens at which a resident auto-compacts (`CLAUDE_CODE_AUTO_COMPACT_WINDOW`); empty = not set, compaction is left to the host's own setup |
| `CC_TMUX_MANAGE_WORKERS` | `1` | Only `1` enables startup revival/GC and background routine scheduling/reaping; `0` leaves worker API routes enabled |
| `CC_TMUX_HOSTS` | `[{"id":"local","label":"Local"}]` | JSON array of 1–32 targets: local, an existing `ssh` alias, or an HQ peer `url`; `ssh` and `url` are mutually exclusive |
| `CC_TMUX_NODE_ID` | machine hostname | Stable, distinct node ID for ownership/cycle detection; 1–128 letters, digits, `_`, `.`, `:`, or `-` |
| `CC_TMUX_TOKEN` | unset | Optional pairing/Bearer secret, at least 32 characters when configured; leave unset/empty for the requested runtime |
| `CC_TMUX_PUBLIC_URL` | unset | Optional HTTPS origin without a path; adds its hostname and origin to the request checks. Works with or without a token; leave empty for direct HTTP |
| `CC_TMUX_STATE_DIR` | `~/.local/state/cc-tmux-api` | Session-history SQLite store and separate push keys/subscriptions/preferences/deduplication/outbox |
| `CC_TMUX_VAPID_SUBJECT` | `CC_TMUX_PUBLIC_URL` | `mailto:` contact or HTTPS subject for push configuration; fleet/lifecycle monitoring runs independently |

The listener configuration is HTTP-only. There are no application certificate or
key settings in this contract; public HTTPS belongs to the external tunnel.

## Mobile configuration

Run this checkout with `uv sync --dev`, then `uv run cc-tmux-api`. A private JSON
configuration file can supply the environment variables above:

```bash
uv run cc-tmux-api --config /path/to/private-config.json
```

The CLI loads configuration before application imports. Existing environment
variables win over file values; arrays/objects become JSON environment strings.
Only `CC_TMUX_*` keys and `BCE_WORKSPACE_DIR` are accepted. Configuration template:

```json
{
  "CC_TMUX_NODE_ID": "hq-laptop",
  "CC_TMUX_PORT": 8377,
  "CC_TMUX_BIND": "127.0.0.1,<this-node-tailscale-ip>:8389",
  "CC_TMUX_ALLOWED_HOSTS": "<this-node-tailscale-ip>",
  "CC_TMUX_TOKEN": "",
  "CC_TMUX_PUBLIC_URL": "",
  "CC_TMUX_HOSTS": [
    {"id": "local", "label": "Local"},
    {"id": "work", "label": "Work", "url": "http://<peer-tailscale-ip>:8389"}
  ]
}
```

Replace the bracketed IP placeholders with the respective machines' addresses.
This example preserves loopback port 8377 and serves Tailscale port 8389 in the
same process. Bare IPv4/IPv6 addresses use `CC_TMUX_PORT`.
Bind and allowed-host values are comma-separated strings, not JSON arrays. Bind
selects network listeners; allowed hosts checks HTTP Host names and does not open
a socket. Existing environment variables override even empty config values, so
the no-pairing launcher must not inherit a token. No browser pairing
step, Tailscale Serve, or Funnel is part of this runtime. This template configures
the local/Tailscale HTTP backend; it is not a completed public-tunnel setup.

For an external HTTPS endpoint, set `CC_TMUX_PUBLIC_URL` to its origin, such as
`https://hq.example.com`, and leave `CC_TMUX_TOKEN` empty for the requested
no-auth runtime. This configuration does not create a listener, proxy, or tunnel.
The [security middleware](src/cc_tmux_api/security.py) continues to reject
unrecognized hosts, cross-site API requests, and non-JSON mutations. Validate
forwarded host/scheme and browser-origin handling when deploying the external
endpoint; record its live verification in the deployment report.

Give each HQ a distinct stable node ID. A target with only `id` and `label` probes
the current machine; `ssh` probes an existing alias using batch-mode SSH and
`python3`; `url` contacts another HQ. SSH probes send source over stdin and install
no daemon. Configure SSH trust separately when using that option.

Run one application process per HQ: locks, action receipts and caches are
process-local. Aggregation does not transfer a peer's worker registry or history
ownership. `CC_TMUX_MANAGE_WORKERS=0` is a preview/operational switch, not a
second-daemon architecture or a read-only API mode.

Adopted sessions retain their existing launcher, process, account, and permissions.
Discovery does not enroll them in the worker registry, revive them, or reap them.
The fleet may also show managed workers, marked `managed`; worker launch/kill and
routines still operate on the coordinator's local worker namespace. Fleet IDs
encode host plus pane/server/process birth identity. They survive polling and
reconnects to the same process, but are not durable conversation IDs after restart.

## Mobile API

### HQ peer cascades

Configured peer `url` values are HTTP(S) origins without credentials, query or
fragment, and with no path other than `/`. Session list/detail/action requests
cascade; worker spawn/kill, routines, one-shot requests and push preferences
remain local to the HQ being called.

Each hop prefixes display host paths and wraps route IDs, preserving
`owner_node_id`, `owner_session_id` and `origin_id`. Duplicate origins are merged,
preferring a reachable copy over an unreachable one. Treat IDs as opaque: changing
a peer route can change a frontend ID even for the same owner. Writes preserve
the revision and request ID through the route; the owner checks the exact pane.

`X-HQ-Path` carries visited node IDs. Cycles, repeated IDs and excessive depth
return 508 (eight-node traversal limit). Peer HTTP calls make one attempt, do not
follow redirects, time out after 20 seconds, and limit responses to 8 MiB. A
transport failure can leave action delivery unknown; no automatic retry occurs.
The current peer client sends no pairing credentials, matching the requested
no-token runtime.

An unavailable peer retains its last successful snapshot in memory when one
exists. Previously non-ended records become `unreachable`, `stale=true`, and
`online=false`; confirmed ended records remain ended. This reachability cache
does not survive restart. A peer never seen successfully contributes an explicit
host error, not invented session history.

### Endpoints

All mutation requests require `Content-Type: application/json`, including empty
bodies (`{}`) for logout and test push. The contracts live in
[server.py](src/cc_tmux_api/server.py), [fleet.py](src/cc_tmux_api/fleet.py), and
[fleet_probe.py](src/cc_tmux_api/fleet_probe.py).

| Method/path | Request or response |
|---|---|
| `GET /api/auth` | `{required, authenticated}`; public |
| `POST /api/auth/login` | `{token}` → `{ok}` and signed pairing cookie; public, rate limited |
| `POST /api/auth/logout` | `{}` → `{ok}`; clears this browser's cookie |
| `GET /api/sessions` | `{node_id, hosts, sessions, updated_at}`; hosts report `available`, lifecycle and optional `error`. Optional `include_ended=false` returns only live sessions across peers; the default retains full history. |
| `GET /api/sessions/{id}` | Session detail, including `tail`, `messages`, recognized `menu` or null, and `transcript_status` on live probe detail |
| `POST /api/sessions/{id}/action` | `{action, revision, request_id, text?, key?, index?, response?}` → `{ok, id, request_id, revision, refresh_required?}` |
| `GET /api/push` | `{available, public_key, reason?}` |
| `POST /api/push/subscribe` | `{subscription}` → `{ok}`; browser PushSubscription JSON |
| `DELETE /api/push/subscribe` | `{endpoint}` → `{ok}` |
| `GET /api/push/preferences` | `{muted: [session_id, ...]}` |
| `POST /api/push/preferences` | `{session_id, muted}` → current preferences |
| `POST /api/push/test` | `{}` → `{sent, failed, pending}`; explicitly sends to enrolled subscriptions |

Session summaries include `id`, `host`, `host_label`, `host_path`, `title`,
`workdir`, `managed`, `federated`, `owner_node_id`, `owner_session_id`, `origin_id`,
`status`, `activity`, `status_emoji`, `has_question`, `attention_kind`, `revision`,
`event_id`, and `notification_eligible`, alongside lifecycle fields below.
Session `updated_at` is the latest known positive event timestamp, tab timestamp,
or mapped transcript modification time, and is null when none is known. Polling
alone does not advance it. Top-level and host `updated_at` values remain snapshot
observation times. A failed host observation is not evidence that its sessions ended.

Live probe detail reports `transcript_status`: `available` (parsed messages),
`identity_missing` (no exact conversation UUID), `file_missing` (no mapped file
found), or `parser_empty` (mapped file yielded no readable messages). Empty
conversation views explain the status and embed terminal output with an Open
terminal control; non-live views label any retained output as last-known.
Transcript recovery uses a bounded, unique cc-notify route tied to the exact
pane/socket/cwd and current process ancestry. A descendant Claude UUID cannot
be attributed to its outer session; there is no newest-file/cwd-only fallback.

### Lifecycle and activity

| Lifecycle | `alive` | Meaning and controls |
|---|---|---|
| `alive` | `true` | Process observed in a successful census; controls still require current identity/revision and recognized input state |
| `ended` | `false` | Successful census confirmed a previously observed process absent; retained summary is read-only |
| `unreachable` | `null` | Availability cannot be established; retain last-known context and disable controls |

`last_seen` is the coordinator time of the last live observation. `ended_at` is
the first successful census confirming absence, not the exact OS exit time. Both
are Unix seconds, separate from activity `updated_at`. Confirmed ends persist
through outages; observing the same identity alive clears its end. A new process
generation has a new ID.

[session_history.py](src/cc_tmux_api/session_history.py) owns
`CC_TMUX_STATE_DIR/session-history.sqlite3`. It stores summaries for directly
probed local/SSH hosts before peer aggregation, never transcript text, terminal
tails, menus or actionable revisions. Ended records expire after 30 days; live
and unreachable records are not age-pruned. Retained local/SSH records clear
`menu`, `control` and `revision` and suppress notification eligibility. Their
`activity` is null for non-live history records, while `last_activity` preserves
the most recent known activity (including records saved before that field was
introduced). `status`, `status_label`, `last_status`, `last_status_label` and opaque
outcome emoji retain prior context; use `lifecycle` for liveness. Live observations
refresh both `activity` and `last_activity`. Known ended detail reads are
read-only and actions return 409. Unreachable detail/action requests can return
a transport error rather than a saved transcript.

Activity and `status_emoji` describe work or an outcome, not process liveness.
Recognized live questions outrank earlier outcome metadata; the probe exposes
`has_question` and `attention_kind`. The UI separates lifecycle and activity,
prioritizes live attention items, and places pending questions above the composer.
Drafts remain available, but ordinary sends are disabled while a question is
open. Old waiting status does not make ended or unreachable sessions actionable.

### Actions and notifications

Actions are `send` (text plus Enter), `type` (text only), `interrupt` (canonical
`C-c`), `key`, `select` (zero-based option), and `submit` (recognized review screen). Text requires a verified empty
prompt, or a focused free-text option for `type`, and is limited to 16,384 UTF-8
bytes. Keys are `Up`, `Down`, `Left`, `Right`, `Space`, `Enter`, `Escape`, `Tab`,
`BTab`, and `C-c`. Supply the latest detail's `revision` and an 8–128 character
`request_id`. The UI sends individual navigation keys and refreshes between steps.
Revisions are opaque. While Claude is working, `send` and `C-c` can tolerate
changing output only when both observations show the same canonically empty input box,
cursor within that box, foreground process and pane identity, with no menu.
The canonical empty-prompt check runs again before writing. All other actions
require the exact observed screen.
Dim input hints are decorations only when that existing prompt reader confirms
emptiness; literal human text and slash commands remain protected.

Stale identity/revision conflicts return 409; validation can return 400/422 and
unavailable hosts return 503. Successful actions require a fresh detail read;
their returned revision describes the checked screen, not an acknowledgement
from Claude. Request receipts suppress repeat execution within this coordinator
process, including uncertain failures. They do not survive restart. Neither the
UI nor transport automatically retries actions; inspect the refreshed session
after uncertainty. Local keyboard input can still race the final tmux write.

The application lifespan always starts the fleet monitor, independently of push
configuration, an open browser, or `CC_TMUX_MANAGE_WORKERS`. Each iteration calls
`fleet.snapshot()` and then waits five seconds; collection time is additional, so
this is not a fixed five-second sampling guarantee. The fleet cache lasts three
seconds. Lifecycle observations continue while the server runs without a browser.
Local/SSH collection through history commit is serialized, preventing an older
census from committing after a newer one and falsely ending sessions.

Only when push is available does the monitor pass that snapshot to
`push.observe(..., deliver=False)` to persist events. A separate asynchronous task
calls `PushService.deliver_pending` on the existing outbox, so a slow provider
does not stall lifecycle collection. Each new session is baselined silently.
Normalized eligible events enqueue short status notifications; muted/no-news
events are suppressed. The SQLite outbox persists per subscriber, retries with
backoff up to five attempts within one hour, and removes 404/410 subscriptions.
Delivery is at-least-once across a crash at provider acceptance. Endpoints are
restricted to browser push providers, with redirects disabled. Preferences are
shared server-wide, not per device. See [notifications.py](src/cc_tmux_api/notifications.py).

The service worker caches only the app shell; API/transcript data is not cached
for offline use. Drafts are stored in browser local storage. Pairing logout clears
the cookie; it does not revoke the shared token or remove push subscriptions.

## Development and validation

```bash
uv sync --dev
uv run pytest -q
node --check src/cc_tmux_api/static/app.js
node --check src/cc_tmux_api/static/sw.js
```

Backend tests mock host actions and push delivery; API tests do not run application
lifespan, except the isolated monitor regression with a mocked fleet. Do not start
the server against the real worker registry for a test:
use a temporary `BCE_WORKSPACE_DIR` and `CC_TMUX_STATE_DIR`, and set
`CC_TMUX_MANAGE_WORKERS=0`. Fleet monitoring still starts without VAPID or push;
mock fleet collection when a test runs the lifespan.

The frontend contract suite uses Playwright from an external npm environment
with Chrome installed:

```bash
MOBILE_BROWSER_ENV=/path/to/playwright-environment node tests/frontend_test.mjs
```

See [the browser evidence index](tests/browser/README.md) for the separately gated
real-preview harness and its evidence. Automated tests and desktop emulation do
not establish native iPhone keyboard behavior, locked-screen push, or live menu
action correctness. Historical implementation evidence is in
[the original devlog](docs/devlog/claude_20261008-mobile-ui-implementation.md).
Current federation/lifecycle checks and deployment limits are recorded in
[the latest handoff](docs/devlog/claude_20261008-federated-hq-lifecycle.md).

## Security

The requested backend leaves the token empty and serves HTTP on
explicit interfaces. An external HTTPS origin can be set independently through
`CC_TMUX_PUBLIC_URL`. API access has no application
authentication in that mode; `/api/auth` returns
`{required:false, authenticated:true}`. Host allowlisting, same-origin checks and
JSON mutation requirements still apply. Public HTTPS termination is supplied by
an external reverse proxy or tunnel; no Serve or Funnel is planned.
The deployed dashboard and API require a shared Authentik login; successful proxy
authentication does not change `/api/auth`'s application-level response. The exact
MCP route instead requires the authenticated bearer described above, with public
OAuth discovery metadata. Preserve both authentication gates when changing routing.
The deployment paths and authentication owner are recorded in [AGENTS.md](AGENTS.md).
Mobile push/PWA device delivery remains unverified; server push
availability means configured, not delivered.

Optional token pairing still covers legacy worker/routine/oneshot routes as well
as sessions and push. Any paired client has the full API, including launching
permission-skipping workers; it is not a read-only role. This optional mode is
not the current deployment plan.

[security.py](src/cc_tmux_api/security.py) accepts `Authorization: Bearer <token>`
or a signed 30-day HttpOnly, SameSite=Strict cookie. Cookies are Secure with an
external URL or HTTPS request. Rotating the token invalidates existing cookies.
Login permits ten attempts per client address per minute. Hostnames are limited
to loopback names, `CC_TMUX_ALLOWED_HOSTS` and the optional public hostname; cross-origin/cross-site API
requests are rejected, and no CORS access is enabled. Treat the private config,
pairing token, and push state as secrets. The state directory is mode 700 and
private key/database files are mode 600.
