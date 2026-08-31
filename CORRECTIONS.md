# Corrections made to the original spec

This build was checked line-by-line against the real `discord.py` and `pyte`
library source (not just recollection) before packaging, because several
parts of the original Phase 5 write-up were based on a different library's
API. The issues below range from "the bot cannot start at all" to "silently
degraded" to "crashes on one specific input." All are fixed in this build.

## 1. The bot could not start (Phase 5 user-app shim)

The original code tried `discord.IntegrationType` / `discord.InteractionContextType`
(these are **Pycord** names, not `discord.py`'s — the two are different,
incompatible forks that both provide a `discord` package), then fell back to
`discord.AppIntegrationType` (misspelled; the real class is `AppInstallationType`)
and passed the result as `integration_types=` / `contexts=` keyword arguments
to `tree.command(...)`.

Real `discord.py` (>=2.4, which `requirements.txt` already pins) doesn't
accept those keyword arguments at all — the feature is exposed via two
decorators, `app_commands.allowed_installs(guilds=, users=)` and
`app_commands.allowed_contexts(guilds=, dms=, private_channels=)`, applied
directly below the command decorator. Since the broken kwargs were passed on
**every** `@tree.command(...)` call, Python would raise a `TypeError` the
moment `bot.py` was imported — the bot could never reach `bot.run()`, even
with `ENABLE_USER_INSTALL=false`.

**Fix:** replaced the enum shim with a small `with_install_scope` decorator
that applies the two real decorators, and used it on every command. Also
simplified `resolve_scope()` to just check `interaction.guild is None` —
real discord.py's `Interaction.context` is itself a flags object (not a
simple enum you can equality-compare), so the original comparison wouldn't
have worked correctly even with the right class names. For a single-user
personal deployment, "was this a DM?" is a sufficient signal.

## 2. `pyte.HistoryStream` doesn't exist

`pyte` has no `HistoryStream` class — `HistoryScreen` is a `Screen` subclass
that any ordinary `pyte.Stream` can feed into (confirmed against pyte's own
examples and API docs). The original `pyte.HistoryStream(self.screen)` would
raise `AttributeError` the first time any session was created — i.e. on the
very first `/cli` command.

**Fix:** `self.stream = pyte.Stream(self.screen)`.

## 3. `/cli`'s `target` parameter — missing default + wrong order

`target: Optional[app_commands.Choice[str]]` had no `= None`, and was
declared *before* the required `input: str`. Two independent problems here:

- Python itself rejects a required parameter after a defaulted one
  (`SyntaxError: non-default argument follows default argument`) once the
  missing default is added naively.
- Discord's slash-command schema requires all required options to precede
  optional ones — even ignoring the Python-level issue, registering the
  command in this order would be rejected by Discord's API.
- Separately, `discord.py` determines "required" from whether the *Python*
  parameter has a default value, not from the `Optional[]` type hint — so as
  originally written (no default), `target` would have been required at the
  Discord level regardless, contradicting the documented "`/cli input:ls -la`
  works without a target" usage.

**Fix:** reordered to `(interaction, input: str, target: ... = None)`.

## 4. `/config audit`'s `channel` parameter — missing default

Same class of bug as #3, on its own: `channel: Optional[discord.TextChannel]`
had no `= None`. Running `/config audit` with no channel — the documented way
to *clear* the audit channel — would make discord.py invoke the callback
missing a required argument and raise `TypeError`, breaking that path.

**Fix:** `channel: Optional[discord.TextChannel] = None`.

## 5. `is_admin()` could crash outside a guild

`getattr(member.guild_permissions, "administrator", False)` still evaluates
`member.guild_permissions` eagerly — `getattr`'s default only protects the
second attribute lookup, not the first. A plain `discord.User` (as seen in
DMs/user-app context) has no `guild_permissions` attribute at all, so this
would raise `AttributeError` if ever called on one. It happened not to be
reachable in the original code's call sites, but was one edit away from a
crash and is now hardened regardless.

**Fix:** `getattr(member, "guild_permissions", None)` guards both lookups.

## 6. 256-color / truecolor terminal output silently lost

`pyte` represents extended colors as **strings** (e.g. `"108"` for a palette
index, or a 6-hex-digit string for RGB), not as Python `int`s. The original
`resolve_color()` only checked `isinstance(value, int)` for palette lookups,
so that branch was effectively dead code — anything using 256-color or
truecolor output (colored `ls`, powerline-style prompts, etc.) silently
rendered in the default gray instead of its real color.

**Fix:** added parsing for numeric-string and hex-string color values.

## 7. Terminal buttons went dead after every bot restart

`TerminalControls(discord.ui.View)` used `timeout=None` (intended as a
persistent view) but never set a `custom_id` on its buttons and was never
re-registered via `bot.add_view(...)`. Both are required for a persistent
view to keep responding to interactions on old messages after a process
restart. This was previously listed in the troubleshooting table as
"expected" — it's a small, contained fix, so it's fixed instead.

**Fix:** added stable `custom_id`s to each button and
`bot.add_view(TerminalControls())` in `on_ready`.

## 8. Minor robustness fixes

- `tree.sync()` ran on **every** `on_ready`, including reconnects — moved
  inside the one-time startup guard to avoid needlessly re-hitting Discord's
  command-sync rate limit on gateway blips.
- `PersistentTerminalSession.process_input()`'s `_capturing` flag is now
  reset in a `finally` block — previously, if both reconnect attempts failed,
  an early `return` could leave it stuck `True`, causing a later command's
  output to get mixed with leftover buffered bytes.

## What was *not* changed

Everything else — `config_store.py`, `health.py`, `file_transfer.py`,
`scheduler.py`, `ai_suggest.py`, `ephemeral.py`, `dashboard.py`, the Docker
exec/PTY plumbing, the rate limiter, the blocklist, and the overall
architecture — matched real library behavior on inspection and is shipped
as originally written.

## New files (not corrections — deployment scaffolding that didn't exist yet)

`Dockerfile.bot`, `docker-compose.yml`, `cli-bot.service`, `.gitignore`, and
`.env.example` (renamed from the bare `.env` in the original spec, so a
placeholder secret file isn't what actually ships). See `README.md`.

## Still worth your attention (not "bugs," but real tradeoffs)

- The bot needs access to the Docker socket/daemon to do its job — that is
  root-equivalent. See the **Security** section in `README.md`.
- `ENABLE_USER_INSTALL=true` currently has no allowlist: anyone who installs
  the app gets a terminal in DMs. Fine if you're the only one with the
  install link; add a gate before sharing it.
- The command blocklist is a substring match, not a sandbox. It stops
  obvious footguns, not a determined user.
