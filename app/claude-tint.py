#!/usr/bin/env python3
"""Tint the current Terminal.app tab for a Claude profile, then restore it.
Usage: claude-tint.py set <profile> | restore   (no-op outside Terminal.app)."""
import json, os, subprocess, sys

HOME = os.path.expanduser("~")
COLORS = os.path.join(HOME, ".claude", "profile-colors.json")


def osa(script):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10).stdout.strip()


def tty():
    return subprocess.run(["ps", "-o", "tty=", "-p", str(os.getppid())], capture_output=True, text=True).stdout.strip()


def tab_script(t, body):
    return f'''tell application "Terminal"
 repeat with w in windows
  repeat with t in tabs of w
   if tty of t is "/dev/{t}" then
    {body}
   end if
  end repeat
 end repeat
end tell'''


def rgb16(c):
    return "{" + ", ".join(str(int(v * 65535)) for v in c) + "}"


def main():
    if os.environ.get("TERM_PROGRAM") != "Apple_Terminal" or len(sys.argv) < 2:
        return
    t = tty()
    state = os.path.join("/tmp", f"claude-tint-{os.getuid()}-{t.replace('/', '_')}.json")
    if sys.argv[1] == "set":
        win = json.load(open(COLORS))[sys.argv[2]]["window"]
        if not win:  # no window colour for this profile: leave the terminal as is
            return
        if not os.path.exists(state):  # remember the original colours once
            out = osa(tab_script(t, "return (background color of t) & (normal text color of t) & (bold text color of t)"))
            if out:
                json.dump([int(x) for x in out.replace(" ", "").split(",")], open(state, "w"))
        osa(tab_script(t, f"set background color of t to {rgb16(win)}\n    set normal text color of t to {{60000, 60000, 60000}}\n    set bold text color of t to {{65535, 65535, 65535}}"))
    elif sys.argv[1] == "restore" and os.path.exists(state):
        v = json.load(open(state))
        osa(tab_script(t, f"set background color of t to {{{v[0]}, {v[1]}, {v[2]}}}\n    set normal text color of t to {{{v[3]}, {v[4]}, {v[5]}}}\n    set bold text color of t to {{{v[6]}, {v[7]}, {v[8]}}}"))
        os.remove(state)


try:
    main()
except Exception:
    pass  # cosmetic only: never block launching claude
