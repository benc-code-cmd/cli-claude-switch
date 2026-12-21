# >>> claude-switch >>>
# Multi-subscription switch: the profile is chosen by the floating button (or `claude-switch use <name>`).
# "default" = ~/.claude ; other profiles live in ~/.claude/profiles/<name>.
# Optional per-profile Git/GitHub/GitLab settings: ~/.claude/profile-env/<name>/env (sourced in a subshell).
claude() {
  local p rc; p="$(cat "$HOME/.claude/profile-active" 2>/dev/null)"
  [ -n "$p" ] && [ -d "$HOME/.claude/profiles/$p" ] || p=default  # empty name would match the profiles/ folder itself
  python3 "$HOME/.claude/switch/claude-tint.py" set "$p" 2>/dev/null
  (
    [ -f "$HOME/.claude/profile-env/$p/env" ] && . "$HOME/.claude/profile-env/$p/env"
    if [ "$p" != "default" ]; then export CLAUDE_CONFIG_DIR="$HOME/.claude/profiles/$p"; else unset CLAUDE_CONFIG_DIR; fi
    command claude "$@"
  )
  rc=$?
  python3 "$HOME/.claude/switch/claude-tint.py" restore 2>/dev/null
  return $rc
}
# <<< claude-switch <<<
