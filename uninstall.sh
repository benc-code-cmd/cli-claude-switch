#!/bin/sh
# Removes the button, CLI and zsh function. Profiles (~/.claude/profiles) and logins are left untouched.
LABEL="com.claude-switch.button"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist" "$HOME/.local/bin/claude-switch" "$HOME/.claude/profile-active"
rm -rf "$HOME/.claude/switch"
[ -f "$HOME/.zshrc" ] && sed -i '' '/# >>> claude-switch >>>/,/# <<< claude-switch <<</d' "$HOME/.zshrc"
echo "claude-switch removed."
