# plugings

A [Claude Code](https://claude.com/claude-code) plugin marketplace by [Rockheung](https://github.com/Rockheung). These are the plugins I use day to day.

## Install

```
/plugin marketplace add Rockheung/plugings
/plugin install <plugin>@plugings    # e.g. /plugin install secrets@plugings
```

The marketplace name is `plugings` (from `.claude-plugin/marketplace.json`), so every plugin installs as `<plugin>@plugings`.

Most per-plugin READMEs and skill texts are written in Korean.

## Plugins

| Plugin | What it ships | Description |
|---|---|---|
| **[config-map](./plugins/config-map)** | skill | Resolves Claude Code configuration across the path cascade and renders it as an interactive map (Artifact). A read-only `collect.sh` scans `~/.claude` and each path's `.claude/settings`, `CLAUDE.md` and `.mcp.json`; picking a path shows its effective settings with inherited/added/disabled badges. Sensitive values are masked. |
| **[git-multi-account](./plugins/git-multi-account)** | skill | Design guide for machines with two or more git/GitHub accounts that removes account switching instead of automating it. Folder location sets identity: `includeIf gitdir` plus a `gh auth token --user` credential helper routes commit author, GPG signing and push auth per folder, independent of the active `gh` account. |
| **[confirm-gate](./plugins/confirm-gate)** | PreToolUse hook (Bash) | Shows a 15-second native macOS dialog (osascript) before risky Bash commands such as `sudo`, `pkill` and destructive git operations. On timeout, irreversible commands are denied and reversible ones allowed; Korean command text is passed through a UTF-8 file so it displays correctly. |
| **[rectify](./plugins/rectify)** | agents: magistrate, examiner, chronicler; skill: rectify-watch | Session self-correction: compares the session's actions against `CLAUDE.md` rules, has separate examiner agents audit each rule category in parallel, and after approval records lessons in the Lessons Learned section of `~/.claude/CLAUDE.md`. `rectify-watch` tails a transcript live and warns early, prioritizing irreversible or outward actions (push, merge, delete). |
| **[lore](./plugins/lore)** | agents: scout, archivist, curator; skills: lore-backup, lore-restore | Three agents for learning an unfamiliar or legacy codebase into a self-maintaining knowledge base: Scout discovers, Archivist decomposes and records, Curator re-verifies recorded facts against current code. `lore-backup` and `lore-restore` archive and restore the KB as tarballs. |
| **[secrets](./plugins/secrets)** | skill + CLI (`secret-store`, `secret-get`, `secret-list`) | Stores logins and API keys GPG-symmetric-encrypted in `~/.secrets/<name>.gpg` instead of plaintext in memory files. The passphrase is only prompted in an interactive shell; from non-interactive paths like Claude Code, lookups succeed only while the gpg-agent cache (12h) is warm, and pinentry is never launched. |
| **[lens](./plugins/lens)** | skill: monitor-session | Streams a Claude Code session or sub-agent transcript (jsonl) in real time using the Monitor tool with `tail -F` and `jq`. An optional `--for "<purpose>"` surfaces only lines relevant to that purpose. |
| **[time-budget](./plugins/time-budget)** | skill + `clock.sh` | Claude cannot sense elapsed time, so this replaces sensing with explicit measurement: `clock.sh start/elapsed` probes `date`, and a backgrounded `sleep N` serves as an alarm. It is explicit about the limits (it cannot interrupt generation inside a turn) and covers reducing time proxies such as round trips, empty turns and output volume. |
| **[mcp-atlassian](./plugins/mcp-atlassian)** | MCP server config | Registers a locally running `ghcr.io/sooperset/mcp-atlassian` container as the HTTP MCP server `atlassian` at `http://127.0.0.1:19100/mcp`. The plugin does not manage the container; start it with `reference/docker-compose.snippet.yml`. A user- or project-scoped MCP server with the same name takes precedence. |
| **[mcp-slack](./plugins/mcp-slack)** | MCP server config | Registers a local `slack-explorer-mcp` container, fronted by a Caddy proxy that injects the `X-Slack-User-Token` header, as the HTTP MCP server `slack` at `http://127.0.0.1:19091/mcp`. Only the proxy is exposed; the containers are started separately from `reference/`. |
| **[php-lsp-proxy](./plugins/php-lsp-proxy)** | LSP server (intelephense) + skill: php-lsp-workspace | Runs Intelephense behind a stdio multiplexing proxy that lazily spawns one instance per git toplevel (worktree-aware), fans out `workspace/symbol` across instances, holds requests until indexing finishes, and logs all JSON-RPC traffic. Supports `.cm`, `.sub`, `.cls` extensions and `shortOpenTag`. Paths in `plugin.json` are hard-coded and must be edited after install (see its README). |
| **[runbook-author](./plugins/runbook-author)** | skill | Method for turning a procedure that finally succeeded after trial and error (UI QA, E2E, infra work) into a runbook skill the next session can reuse without rediscovery. It keeps the exact passing code next to failed variants, commands that measure values instead of stale values, and pitfalls tied to the incident they came from. |
| **[session-delegation](./plugins/session-delegation)** | skill | Procedures for handing work to another Claude session and getting results back, separately for an already-running session (SendMessage, no polling), a new session started in herdr, and a Remote Control session on another machine. Covers pinning the address with `--remote-control <name>`, launching herdr-driven sessions with `--settings '{"tui":"default"}'` so `pane read` works, permission mode, session replacement, new-machine bootstrap, and verifying replies before relaying them. |
| **[cli-command-tree](./plugins/cli-command-tree)** | SessionStart hook | Injects the `claude` CLI's command-name tree (about 0.4 KB) into context at every session start, so existing commands are not overlooked. It parses `--help` output and caches by `claude --version`, so a normal start is one file read and a CLI upgrade triggers a re-parse; tests use recorded help fixtures. |
| **[figma-cli](./plugins/figma-cli)** | skill: figma + `fig` CLI | Zero-dependency CLI for the Figma desktop app's Dev Mode MCP server (`127.0.0.1:3845`), so large responses (about 65 KB per node from `get_design_context`) go to files and are grepped instead of entering the conversation. Accepts pasted Figma URLs, caches the MCP session id, adds `tree` and `find` over `get_metadata`, saves screenshots as PNG, and reaches all tools via `fig call`. |
| **[i-will-do-it-later](./plugins/i-will-do-it-later)** | skill + compiled binaries | Used when the model is about to suggest stopping for the day: it records deferred work, cleans up uncommitted changes and processes it started, then a bundled binary sends `/exit` to its own herdr pane. Binaries for darwin/linux on arm64/x64 are included; the permission rule allowing the binary must be added by the user. |
| **[tart-vm](./plugins/tart-vm)** | skill | Operating a dedicated macOS VM for agents with Tart: running it outside the session (`nohup`), `--no-usb-accessories` to restore Korean input in the guest, `tart exec` (GUI session, exit codes, `-i` stdin, binary transfer), guest screen capture, network modes, and reset/backup via digest clone and APFS clone. |
| **[ponytail](./plugins/ponytail)** | skills, hooks (vendored fork) | Fork of [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) 4.9.0 ("lazy senior dev" mode, MIT) with two sentences changed: the laziest solution must satisfy all stated requirements, including how data grows, not just work; and the shortest diff must remove the cause. Fixes that only hide a symptom or rebuild everything on each run count as incomplete. |
| **[eco-mode](./plugins/eco-mode)** | skill | Working mode where this session stays an orchestrator: implementation, investigation and fixes go to Claude Code launched with `ccx <server>` in a new herdr tab (the argument is a server name from `ccx ls`), and adversarial review goes to `advisor`. The turn is awaited with `herdr agent prompt --wait`, completion is judged by an `ECO-DONE` marker in the result file, and the review-fix loop has explicit exit conditions. |
| **[herdr-server-update](./plugins/herdr-server-update)** | skill + `update.sh` | Updates the herdr server from inside a herdr pane, where `herdr update` refuses to run, by running `herdr update --handoff` as a one-shot launchd job (macOS). Open panes stay up; it inherits the server environment, backs up the binary, waits for the exit code and cleans up the job. |
| **[read-ledger](./plugins/read-ledger)** | function-hook mod | Records which line ranges of registered normative documents were read with the Read tool, and blocks Agent prompts, Write, Bash and the final answer that cite a document not read in full. Documents and trigger regexes come from `~/.claude/normative-docs.json`; sub-agent reads and Bash reads (`sed`, `grep`) are not counted, and the ledger resets after compaction or `/clear`. |
| **[tfar](https://github.com/Rockheung/tfar-harness)** | skill (linked from another repo) | Keeps facts as an Asof ledger with the `tfar` command line: who said what, from when it holds, and when it was learned, so one can ask what holds now, what held then, and what was believed at an earlier time. The plugin lives in the `Rockheung/tfar-harness` repository (private); this marketplace only links to it. |
| **[stop-gate](./plugins/stop-gate)** | Stop command hook | When a turn is about to end, a separate model reads the transcript and blocks the stop if work remains that could run now without user input, telling Claude to hand it to a background subagent. Pending user decisions, pending approvals, running background tasks and finished work don't count, and neither does re-fetching a URL already fetched within 6 minutes. |

## Not here: tools that publish their own skills

**[tirno](https://github.com/Rockheung/tirno)**, a multi-session browser automation CLI on raw CDP, publishes its five skills (`tirno`, `tirno-runbook`, `tirno-mcp`, `tirno-sw-override`, `tirno-origin-relay`) from its own marketplace:

```
/plugin marketplace add Rockheung/tirno
/plugin install tirno@tirno
```

They are not copied here. Skills need to move with the tool's version, and publishing them in two marketplaces lets the stale copy linger unnoticed.

## Principle

Measure, don't guess. Plugins that report configuration or state read the actual files with read-only scripts instead of relying on the model's memory, and mask sensitive values (tokens, env values, file contents) at scan time.

## License

MIT. Vendored code keeps its original license (ponytail: MIT, Dietrich Gebert).
