# cli-claude-switch — several Claude subscriptions, one click

A floating macOS button plus a `claude` shell function. Each Claude subscription (personal, work, client…) gets its own **profile**, and **new terminals** use the one you picked. One-pagers: [English](docs/ONE-PAGER.en.html) · [Français](docs/ONE-PAGER.fr.html) (download and open in a browser).

## Requirements
macOS, Python 3 (`xcode-select --install` if missing), zsh, internet access (only for `pip install pyobjc` during installation).

## Install (2 min)
Double-click **Installer.command**, or in a terminal:
```sh
git clone https://github.com/benc-code-cmd/cli-claude-switch.git
cd cli-claude-switch && ./install.sh
```
If macOS refuses to open the file (archive received by mail or Teams): right-click > Open, or run
`xattr -dr com.apple.quarantine cli-claude-switch`.

The installer (interactive, in French) asks:
1. how many Claude accounts you have;
2. the name of each;
3. a sober colour for each (8 dark shades, previewed in the terminal).

Before asking, the installer checks whether Claude Code is logged in on this Mac:
- **An account is already logged in** (`~/.claude`): its e-mail is displayed and the installer asks **which name of your list it is** (Enter = the 1st). That entry becomes the `default` profile (your existing `~/.claude`, unchanged); all the others are new profiles.
- **No account is logged in** (or no `~/.claude`): the installer says so, still creates every profile, and tells you to run `/login` **in each of them, the first one included**. It also warns if the `claude` command is not found.

Then open a **new** terminal, click the button (bottom left) to choose the account, and run `claude`.
For each profile that is not logged in yet, run `/login` once with the right account (`claude-switch list` flags them `[not logged in]`). Re-running `./install.sh` reconfigures everything.

## Usage
- **Button**: click → menu of profiles, each with its colour. **Settings** (« Paramètres ») is a submenu for the current profile, with **Colour of "profile"…** (« Couleur de « profil »… ») and **Git accounts of "profile"…** (see below). The colour can be changed at any time: the first choice is **No tint** (« Aucune teinte »: neutral grey button, and the terminal keeps its own background), followed by the 8 palette colours (it applies to the next `claude` launches). At the bottom: **Add a profile…** (menu label « Ajouter un profil… »; name + colour; the profile is created and selected) and **Delete a profile** (« Supprimer un profil »; its folder goes to the Trash, so it is recoverable; the `default` profile cannot be deleted).
- **Placement**: the button sits to the left of the Dock at a fixed height (vertically centred on it). Its width is **100 px** (`BTN_W`); it only shrinks, down to `BTN_MIN` (30 px, label truncated), when the Dock gets close, so it is never behind the Dock. Constants are at the top of `~/.claude/switch/switch_button.py`. The Dock's left edge is measured **exactly through the macOS Accessibility permission** (asked once at startup: allow « Python » in System Settings > Privacy & Security > Accessibility; only the Dock's position is read). Without it, the width falls back to an estimate from the Dock preferences and running apps, which cannot see minimised windows and may be too optimistic. It repositions itself when the Dock changes; a manual drag is kept until the next change. Dock on the side: bottom left.
- **Git accounts (optional)**: **Settings > Git accounts of "profile"…** (« Comptes Git de « profil »… ») (also offered when creating a profile). Set the commit name and e-mail, and tick GitHub and/or GitLab (host, `gitlab.com` by default). `claude` then uses, for that profile only, its own `gh`, its own `glab` and its git identity; nothing changes in your terminal outside `claude`. Log in once per profile, in a new terminal: `claude-switch run gh auth login` and/or `claude-switch run glab auth login --hostname <host>`. Settings live in `~/.claude/profile-env/<profile>/` (the `glab` config is there too and goes to the Trash with the profile; kept on uninstall). **`gh` keeps its token in the macOS Keychain, not in this folder**: before deleting a profile that has a GitHub account, select it and run `claude-switch run gh auth logout`.
- **CLI**: `claude-switch list | current | use <name> | add <name> | run <command…>` (`list` marks profiles with no Claude login: `[not logged in]`)
- The `default` profile is your existing `~/.claude`, left unchanged (it is the account you matched to your list at install time).

## How it works
- A profile is a `CLAUDE_CONFIG_DIR` (`~/.claude/profiles/<name>`): history, login and quotas are separate. The active profile name is stored in `~/.claude/profile-active`.
- The `claude` zsh function (block in `~/.zshrc`, see [`zshrc-snippet.zsh`](zshrc-snippet.zsh)) reads the active profile, sets `CLAUDE_CONFIG_DIR` (and the optional per-profile git/gh/glab env) in a subshell, then runs the real `claude`. It does **not** switch a session that is already open.
- Colours and labels: `~/.claude/profile-colors.json` (created by the installer). The terminal background is tinted with the profile colour (darker), **in Terminal.app only**, by `app/claude-tint.py`; on first run macOS asks to let Terminal control itself. Temporary tint state is written to `/tmp/claude-tint-*.json`.
- The LaunchAgent `com.claude-switch.button` runs `hud.py` in a private venv (`~/.claude/switch/.venv`, PyObjC); it hosts the button (`switch_button.py`) and the rainbow border animation (`rainbow.py`). The interface is in French.

## Shared vs separate

| | Shared (symlink to `~/.claude`) | Separate (per profile) |
|---|---|---|
| Configuration | `settings.json`, `CLAUDE.md`, `commands`, `skills`, `agents`, `hooks`, `plugins` | |
| Login and quotas | | `.claude.json` |
| Session transcripts (`/resume`, `--continue`) | | `projects/`, `sessions/` |
| Prompt history (up arrow) | | `history.jsonl` |
| Other working data | | `file-history/`, `plans/`, `session-env/`, `cache/`, … |

Sessions started under one profile are therefore invisible from the others. Editing a shared item (e.g. a skill) in any profile changes it for all of them.

## Layout
| Path | Role |
|---|---|
| `install.sh`, `Installer.command` | Interactive installer (re-runnable); the `.command` wrapper is for double-click |
| `uninstall.sh` | Removes the button, CLI and zsh function |
| `claude-switch` | The CLI (installed to `~/.local/bin/`) |
| `zshrc-snippet.zsh` | The `claude` function injected into `~/.zshrc` |
| `app/` | Button (`switch_button.py`), entry point and overlays (`hud.py`, `rainbow.py`), Terminal tinting (`claude-tint.py`), `palette.txt`, `requirements.txt` |
| `docs/ONE-PAGER.en.html`, `docs/ONE-PAGER.fr.html` | One-page presentations (English / French) |

## What it touches
Only `~/.claude/` (profiles, `profile-active`, `profile-colors.json`, `profile-env/`, `switch/`), `~/.local/bin/claude-switch`, one block in `~/.zshrc` and one LaunchAgent. One macOS permission is asked: **Accessibility for « Python »**, only to read the Dock's position (see Placement); the button works without it, less precisely, and uninstalling does not remove the entry from that list (remove it by hand in System Settings). Network is used only for `pip install` of the PyObjC packages at install time; no telemetry, no credentials read. To detect the login state, the installer and `claude-switch list` only check locally whether `~/.claude.json` (or `<profile>/.claude.json`) holds an account; the installer shows its e-mail on screen and never stores or sends it.

## Uninstall
`./uninstall.sh` (profiles, logins and `profile-colors.json` are kept).
