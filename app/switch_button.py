"""Floating button (bottom-left, all Spaces) that picks which Claude subscription new terminals use.
Writes the profile name to ~/.claude/profile-active; the `claude` shell function reads it.
Profiles = "default" (~/.claude) + every folder in ~/.claude/profiles/."""
import colorsys
import hashlib
import json
import os
import re
import subprocess

import objc
from ApplicationServices import (AXIsProcessTrusted, AXIsProcessTrustedWithOptions, AXUIElementCopyAttributeValue,
                                 AXUIElementCreateApplication, AXValueGetValue, kAXTrustedCheckOptionPrompt,
                                 kAXValueCGPointType, kAXValueCGSizeType)
from AppKit import (NSAlert, NSAlertFirstButtonReturn, NSApplication, NSBackingStoreBuffered, NSBezierPath,
                    NSButton, NSColor, NSFloatingWindowLevel, NSFont, NSFontAttributeName,
                    NSForegroundColorAttributeName, NSImage, NSMenu, NSMenuItem, NSPanel, NSPopUpButton, NSRunningApplication,
                    NSApplicationActivationPolicyRegular, NSScreen, NSTextField, NSView, NSWorkspace, NSWindowCollectionBehaviorCanJoinAllSpaces,
                    NSWindowCollectionBehaviorFullScreenAuxiliary, NSWindowStyleMaskBorderless,
                    NSWindowStyleMaskNonactivatingPanel)
from Foundation import NSAttributedString, NSFileManager, NSMakePoint, NSMakeRect, NSObject, NSTimer, NSURL, NSUserDefaults
from rainbow import rainbow_ring

CLAUDE = os.path.expanduser("~/.claude")
ACTIVE = os.path.join(CLAUDE, "profile-active")
PROFILES_DIR = os.path.join(CLAUDE, "profiles")
ENV_DIR = os.path.join(CLAUDE, "profile-env")  # per-profile git/gh/glab settings
COLORS_FILE = os.path.join(CLAUDE, "profile-colors.json")  # optional: {"name": {"button": [r,g,b]}}
PALETTE_FILE = os.path.join(CLAUDE, "switch", "palette.txt")
CLI = os.path.expanduser("~/.local/bin/claude-switch")
BTN_H, PAD, H = 32, 5, 42
# Dock-aware placement: the button sits left of the Dock at a fixed height (centred on it). Its width is BTN_W,
# and only shrinks (down to BTN_MIN, label truncated) when the Dock gets close, so it is never behind the Dock.
MARGIN = 12                # gap to the screen's left edge and to the Dock
BTN_W = 100                # normal width
BTN_MIN = 30               # narrowest it gets
BTN_R = 7


def profiles():
    names = ["default"]
    if os.path.isdir(PROFILES_DIR):
        names += sorted(d for d in os.listdir(PROFILES_DIR) if os.path.isdir(os.path.join(PROFILES_DIR, d)))
    return names


def read_profile():
    try:
        p = open(ACTIVE).read().strip()
    except OSError:
        p = ""
    return p if p in profiles() else "default"


def label(name):
    try:
        return json.load(open(COLORS_FILE))[name]["label"]
    except (OSError, ValueError, KeyError):
        return name.capitalize()


def color(name):
    try:
        return tuple(json.load(open(COLORS_FILE))[name]["button"])
    except (OSError, ValueError, KeyError):
        h = int(hashlib.md5(name.encode()).hexdigest()[:4], 16) / 65535  # stable colour per profile
        return colorsys.hsv_to_rgb(h, 0.6, 0.6)



def palette():
    """[(name, (r, g, b))] read from palette.txt (shared with install.sh)."""
    out = []
    for line in open(PALETTE_FILE).read().splitlines():
        if "|" in line:
            n, h = line.split("|")
            out.append((n, tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))))
    return out


def clean_name(raw):
    """Same rule as install.sh: lowercase, [a-z0-9_-] only."""
    return re.sub(r"[^a-z0-9_-]", "-", raw.strip().lower()).strip("-")


NO_TINT = "Aucune teinte"            # first choice of every colour list: terminal keeps its own background
NEUTRAL = (0.30, 0.30, 0.30)         # button colour when there is no tint


def save_colors(name, rgb, keep_label=False):
    """rgb=None means "no tint": neutral button, and claude-tint.py leaves the terminal untouched (window: null)."""
    try:
        data = json.load(open(COLORS_FILE))
    except (OSError, ValueError):
        data = {}
    lbl = data.get(name, {}).get("label") if keep_label else None
    data[name] = {"label": lbl or name.capitalize(),
                  "button": [round(v, 3) for v in (rgb or NEUTRAL)],
                  "window": [round(v * 0.35, 3) for v in rgb] if rgb else None}
    json.dump(data, open(COLORS_FILE, "w"), indent=2)


def is_tinted(name):
    try:
        return bool(json.load(open(COLORS_FILE))[name]["window"])
    except (OSError, ValueError, KeyError):
        return True


def forget_colors(name):
    try:
        data = json.load(open(COLORS_FILE))
        data.pop(name, None)
        json.dump(data, open(COLORS_FILE, "w"), indent=2)
    except (OSError, ValueError):
        pass



def git_settings(name):
    try:
        return json.load(open(os.path.join(ENV_DIR, name, "settings.json")))
    except (OSError, ValueError):
        return {}


def save_git(name, git_name, email, github, gitlab):
    """Write ~/.claude/profile-env/<name>/{env,gitconfig,settings.json}; all-empty settings clear them.
    `claude()` sources `env` in a subshell, so gh/glab/git use this profile's accounts only inside claude."""
    d = os.path.join(ENV_DIR, name)
    files = [os.path.join(d, f) for f in ("env", "gitconfig", "settings.json")]
    if not (git_name or email or github or gitlab):
        for f in files:
            if os.path.exists(f):
                os.remove(f)
        return
    q = lambda v: '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    cfg = ["[include]", "\tpath = ~/.gitconfig"]
    if git_name or email:
        cfg.append("[user]")
        cfg += ["\tname = " + q(git_name)] if git_name else []
        cfg += ["\temail = " + q(email)] if email else []
    for host, tool in ((github and "github.com", "gh"), (gitlab, "glab")):
        if host:
            cfg += ['[credential "https://%s"]' % host, "\thelper =", "\thelper = !%s auth git-credential" % tool]
    env = ['export GIT_CONFIG_GLOBAL="$HOME/.claude/profile-env/%s/gitconfig"' % name]
    if github:
        env.append('export GH_CONFIG_DIR="$HOME/.claude/profile-env/%s/gh"' % name)
    if gitlab:
        env.append('export GLAB_CONFIG_DIR="$HOME/.claude/profile-env/%s/glab"' % name)
    os.makedirs(d, exist_ok=True)
    open(files[0], "w").write("\n".join(env) + "\n")
    open(files[1], "w").write("\n".join(cfg) + "\n")
    json.dump({"name": git_name, "email": email, "github": bool(github), "gitlab": gitlab}, open(files[2], "w"))


def swatch(rgb):
    img = NSImage.alloc().initWithSize_((14, 14))
    img.lockFocus()
    NSColor.colorWithCalibratedRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], 1.0).set()
    NSBezierPath.fillRect_(NSMakeRect(0, 0, 14, 14))
    img.unlockFocus()
    return img


def ask(title, text, ok, accessory=None, cancel="Annuler"):
    """Modal alert; True if the first button was clicked."""
    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    a = NSAlert.alloc().init()
    a.setMessageText_(title)
    a.setInformativeText_(text)
    a.addButtonWithTitle_(ok)
    if cancel:
        a.addButtonWithTitle_(cancel)
    if accessory is not None:
        a.setAccessoryView_(accessory)
        a.window().setInitialFirstResponder_(accessory.subviews()[0])
    return a.runModal() == NSAlertFirstButtonReturn


def dock_left_ax():
    """x of the Dock's left edge measured through Accessibility (exact, minimised windows included), or None
    when the permission is missing or the Dock does not answer."""
    if not AXIsProcessTrusted():
        return None
    apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_("com.apple.dock")
    if not apps:
        return None
    err, kids = AXUIElementCopyAttributeValue(AXUIElementCreateApplication(apps[0].processIdentifier()), "AXChildren", None)
    for k in (kids if err == 0 and kids else []):
        e, role = AXUIElementCopyAttributeValue(k, "AXRole", None)
        e2, pos = AXUIElementCopyAttributeValue(k, "AXPosition", None)
        if e == 0 and e2 == 0 and role == "AXList":
            ok, pt = AXValueGetValue(pos, kAXValueCGPointType, None)
            if ok:
                return pt.x
    return None


def dock_geometry():
    """(thickness, x of the left edge) of a bottom Dock on the main screen, or None if it is on a side.
    The left edge is exact with the Accessibility permission; without it, it is estimated from the Dock
    preferences and running apps (blind to minimised windows, so the button may then end up behind the Dock)."""
    scr = NSScreen.screens()[0]
    f, v = scr.frame(), scr.visibleFrame()
    d = NSUserDefaults.alloc().initWithSuiteName_("com.apple.dock")
    if (d.objectForKey_("orientation") or "bottom") != "bottom":
        return None
    tile = float(d.objectForKey_("tilesize") or 64)
    thick = v.origin.y - f.origin.y
    if thick < 1:  # auto-hide: use the height the Dock has when it shows
        thick = tile + 26
    left = dock_left_ax()
    if left is not None:
        return thick, left - 4  # 4 = the Dock's rounded border sticks out of its item list
    pinned = [(a.get("tile-data") or {}).get("bundle-identifier") for a in (d.objectForKey_("persistent-apps") or [])]
    running = {a.bundleIdentifier() for a in NSWorkspace.sharedWorkspace().runningApplications()
               if a.activationPolicy() == NSApplicationActivationPolicyRegular and a.bundleIdentifier()}
    extra = len(running - set(pinned) - {"com.apple.finder"})
    sr = d.objectForKey_("show-recents")
    recents = len(d.objectForKey_("recent-apps") or []) if sr is None or sr else 0
    items = len(pinned) + extra + recents + len(d.objectForKey_("persistent-others") or []) + 2  # + Finder + Trash
    length = min(items * (tile + 6) + 46, f.size.width * 0.9)  # 46 = separators and padding
    return thick, (f.size.width - length) / 2 - 16  # 16 = tolerance on the estimate


class SwitchPanel(NSObject):
    def init(self):
        self = objc.super(SwitchPanel, self).init()
        self.btn_w, self.target = BTN_W, None
        W = PAD + self.btn_w + PAD
        self.panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, W, H), NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
            NSBackingStoreBuffered, False)
        self.panel.setLevel_(NSFloatingWindowLevel)
        self.panel.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces
                                          | NSWindowCollectionBehaviorFullScreenAuxiliary)
        self.panel.setMovableByWindowBackground_(True)
        self.panel.setHidesOnDeactivate_(False)
        self.panel.setOpaque_(False)
        self.panel.setBackgroundColor_(NSColor.clearColor())
        self.root = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
        self.panel.setContentView_(self.root)
        self.ring = rainbow_ring(0, 0, W, H, border=2.5, radius=BTN_R + PAD)
        self.root.addSubview_(self.ring)
        self.bg = NSView.alloc().initWithFrame_(NSMakeRect(PAD, (H - BTN_H) // 2, self.btn_w, BTN_H))
        self.bg.setWantsLayer_(True)
        self.bg.layer().setCornerRadius_(BTN_R)
        self.root.addSubview_(self.bg)
        self.btn = NSButton.alloc().initWithFrame_(NSMakeRect(0, 0, self.btn_w, BTN_H))
        self.btn.setBordered_(False)
        self.btn.cell().setLineBreakMode_(4)  # NSLineBreakByTruncatingTail: a narrow button cuts the label
        self.btn.setTarget_(self)
        self.btn.setAction_("clicked:")
        self.btn.setToolTip_("Choose the Claude subscription used by new terminals")
        self.bg.addSubview_(self.btn)
        if not AXIsProcessTrusted():  # one-time macOS prompt: exact Dock measurement (see README)
            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
        self.update_title()
        self.place()
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(2, self, "tick:", None, True)
        self.panel.orderFrontRegardless()
        return self

    @objc.python_method
    def place(self):
        """Centre the button vertically on the Dock (fixed) and size only its WIDTH from the free space left of
        the Dock, so it never goes behind it. Re-applied only when the target changes, so a manual drag of the
        button is kept until the Dock changes."""
        scr = NSScreen.screens()[0]
        f, v = scr.frame(), scr.visibleFrame()
        geo = dock_geometry()
        if geo is None:
            w, x, cy = BTN_W, v.origin.x + MARGIN, v.origin.y + 8 + H / 2
        else:
            thick, left = geo
            space = left - f.origin.x - 2 * MARGIN - 2 * PAD  # free width between the screen edge and the Dock
            w = max(BTN_MIN, min(BTN_W, space))
            x, cy = f.origin.x + MARGIN, f.origin.y + thick / 2  # vertical position never changes with the Dock length
        w = round(w)
        target = (w, round(x), round(cy))
        if target == self.target:
            return
        self.target, self.btn_w, W = target, w, PAD + w + PAD
        self.panel.setFrame_display_(NSMakeRect(x, cy - H / 2, W, H), True)
        self.root.setFrame_(NSMakeRect(0, 0, W, H))
        self.ring.setFrame_(NSMakeRect(0, 0, W, H))
        self.bg.setFrame_(NSMakeRect(PAD, (H - BTN_H) // 2, w, BTN_H))
        self.btn.setFrame_(NSMakeRect(0, 0, w, BTN_H))

    def tick_(self, _):
        self.place()
        self.update_title()  # follows changes made from the CLI too

    @objc.python_method
    def update_title(self):
        cur = read_profile()
        attrs = {NSForegroundColorAttributeName: NSColor.whiteColor(),
                 NSFontAttributeName: NSFont.systemFontOfSize_weight_(13, 0.5)}
        self.btn.setAttributedTitle_(NSAttributedString.alloc().initWithString_attributes_(label(cur), attrs))
        r, g, b = color(cur)
        self.bg.layer().setBackgroundColor_(NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0).CGColor())

    def clicked_(self, sender):
        menu, cur = NSMenu.alloc().init(), read_profile()
        for name in profiles():
            it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(label(name), "choose:", "")
            it.setTarget_(self)
            it.setRepresentedObject_(name)
            it.setState_(1 if name == cur else 0)
            menu.addItem_(it)
        menu.addItem_(NSMenuItem.separatorItem())
        add = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Ajouter un profil…", "add:", "")
        add.setTarget_(self)
        menu.addItem_(add)
        sub_set = NSMenu.alloc().init()                     # "Paramètres" submenu: settings of the current profile
        for title, action in (("Couleur de « %s »…" % label(cur), "recolor:"),
                              ("Comptes Git de « %s »…" % label(cur), "git:")):
            it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, "")
            it.setTarget_(self)
            sub_set.addItem_(it)
        settings = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Paramètres", None, "")
        settings.setSubmenu_(sub_set)
        menu.addItem_(settings)
        others = [n for n in profiles() if n != "default"]
        if others:
            sub = NSMenu.alloc().init()
            for name in others:
                it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(label(name), "remove:", "")
                it.setTarget_(self)
                it.setRepresentedObject_(name)
                sub.addItem_(it)
            rm = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Supprimer un profil", None, "")
            rm.setSubmenu_(sub)
            menu.addItem_(rm)
        menu.popUpMenuPositioningItem_atLocation_inView_(None, NSMakePoint(0, BTN_H + 4), sender)

    def add_(self, _):
        colors = palette()
        used = {tuple(round(v, 3) for v in color(n)) for n in profiles()}
        field = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 34, 260, 24))
        field.setPlaceholderString_("Nom (ex. boulot, client)")
        pop = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 260, 26), False)
        pop.addItemWithTitle_(NO_TINT)
        pop.lastItem().setImage_(swatch(NEUTRAL))
        for n, rgb in colors:
            pop.addItemWithTitle_(n)
            pop.lastItem().setImage_(swatch(rgb))
        free = [i + 1 for i, (_, rgb) in enumerate(colors) if tuple(round(v, 3) for v in rgb) not in used]
        pop.selectItemAtIndex_(free[0] if free else 1)
        box = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 260, 62))
        box.addSubview_(field)
        box.addSubview_(pop)
        while ask("Ajouter un profil Claude", "Nom et couleur du nouveau compte :", "Ajouter", box):
            name = clean_name(field.stringValue())
            if not name or name == "default" or name in profiles():
                ask("Nom invalide", "Nom vide, réservé (« default ») ou déjà utilisé.", "OK", cancel=None)
                continue
            try:
                subprocess.run([CLI, "add", name], check=True, capture_output=True)
            except (OSError, subprocess.CalledProcessError):
                ask("Échec", "Impossible de créer le profil.", "OK", cancel=None)
                return
            i = pop.indexOfSelectedItem()
            save_colors(name, colors[i - 1][1] if i > 0 else None)
            with open(ACTIVE, "w") as f:
                f.write(name + "\n")
            self.update_title()
            ask("Profil « %s » créé et sélectionné" % name,
                "Ouvrez un nouveau terminal, lancez « claude » puis /login avec ce compte (une seule fois).",
                "OK", cancel=None)
            self.git_dialog(name)
            return

    def recolor_(self, _):
        name = read_profile()
        colors = palette()
        cur = tuple(round(v, 3) for v in color(name))
        pop = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 260, 26), False)
        pop.addItemWithTitle_(NO_TINT)                      # base choice, always first
        pop.lastItem().setImage_(swatch(NEUTRAL))
        for n, rgb in colors:
            pop.addItemWithTitle_(n)
            pop.lastItem().setImage_(swatch(rgb))
        if not is_tinted(name):
            pop.selectItemAtIndex_(0)
        else:
            hit = [i + 1 for i, (_, rgb) in enumerate(colors) if tuple(round(v, 3) for v in rgb) == cur]
            if not hit:                                      # custom colour not in the palette: keep it selectable
                pop.addItemWithTitle_("Couleur actuelle")
                pop.lastItem().setImage_(swatch(cur))
            pop.selectItemAtIndex_(hit[0] if hit else pop.numberOfItems() - 1)
        box = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 260, 26))
        box.addSubview_(pop)
        if not ask("Couleur de « %s »" % label(name),
                   "« %s » = aucune teinte : le terminal garde son fond habituel. S'applique aux prochains lancements de claude."
                   % NO_TINT, "Appliquer", box):
            return
        i = pop.indexOfSelectedItem()
        if pop.titleOfSelectedItem() == "Couleur actuelle":
            return                                           # kept the current custom colour
        save_colors(name, colors[i - 1][1] if i > 0 else None, keep_label=True)
        self.update_title()

    def git_(self, _):
        self.git_dialog(read_profile())

    @objc.python_method
    def git_dialog(self, name):
        st = git_settings(name)
        box = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 260, 124))
        fname = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 96, 260, 24))
        fname.setPlaceholderString_("Nom pour les commits (ex. Jean Dupont)")
        fname.setStringValue_(st.get("name", ""))
        femail = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 64, 260, 24))
        femail.setPlaceholderString_("E-mail pour les commits")
        femail.setStringValue_(st.get("email", ""))
        gh = NSButton.alloc().initWithFrame_(NSMakeRect(0, 38, 260, 20))
        gh.setButtonType_(3)  # checkbox
        gh.setTitle_("Compte GitHub (gh)")
        gh.setState_(1 if st.get("github") else 0)
        gl = NSButton.alloc().initWithFrame_(NSMakeRect(0, 10, 100, 20))
        gl.setButtonType_(3)
        gl.setTitle_("Compte GitLab")
        gl.setState_(1 if st.get("gitlab") else 0)
        host = NSTextField.alloc().initWithFrame_(NSMakeRect(104, 8, 156, 24))
        host.setPlaceholderString_("gitlab.com")
        host.setStringValue_(st.get("gitlab", ""))
        for v in (fname, femail, gh, gl, host):
            box.addSubview_(v)
        while ask("Comptes Git de « %s »" % label(name),
                  "Facultatif : relie ce profil à ses propres comptes. Tout vide = réglages supprimés.",
                  "Enregistrer", box, cancel="Plus tard"):
            gname, email, hst = (str(x.stringValue()).strip() for x in (fname, femail, host))
            use_gl = bool(gl.state()) or bool(hst)
            hst = (hst or "gitlab.com") if use_gl else ""
            if '"' in gname + email or "\\" in gname + email or (email and not re.fullmatch(r"[^\s@]+@[^\s@]+", email)) \
                    or (hst and not re.fullmatch(r"[A-Za-z0-9.-]+", hst)):
                ask("Valeur invalide", "Vérifiez l'e-mail et l'hôte GitLab (ex. gitlab.com).", "OK", cancel=None)
                continue
            save_git(name, gname, email, bool(gh.state()), hst)
            todo = (["  claude-switch run gh auth login"] if gh.state() else []) + \
                   (["  claude-switch run glab auth login --hostname " + hst] if hst else [])
            ask("Enregistré",
                "Pour que ce profil soit pris en compte, ouvrez un nouveau terminal."
                + ("\n\nPuis, une seule fois, connectez-vous :\n" + "\n".join(todo) if todo else ""),
                "OK", cancel=None)
            return

    def remove_(self, item):
        name = str(item.representedObject())
        gh_note = ("\n\nCe profil a un compte GitHub : son token est dans le Trousseau macOS, pas dans le dossier. "
                   "Pour le retirer, sélectionnez ce profil puis lancez « claude-switch run gh auth logout »."
                   if os.path.isdir(os.path.join(ENV_DIR, name, "gh")) else "")
        if not ask("Supprimer « %s » ?" % label(name),
                   "Le login et l'historique de ce profil seront mis à la corbeille "
                   "(récupérables). Le compte Claude lui-même n'est pas touché." + gh_note, "Supprimer"):
            return
        path = os.path.join(PROFILES_DIR, name)
        ok, _, err = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(
            NSURL.fileURLWithPath_(path), None, None)
        if not ok:
            ask("Échec", "Impossible de mettre le profil à la corbeille : %s" % err, "OK", cancel=None)
            return
        forget_colors(name)
        env = os.path.join(ENV_DIR, name)  # may hold gh/glab tokens: trash it with the profile
        if os.path.isdir(env):
            NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(env), None, None)
        try:
            was_active = open(ACTIVE).read().strip() == name
        except OSError:
            was_active = False
        if was_active:
            with open(ACTIVE, "w") as f:
                f.write("default\n")
        self.update_title()

    def choose_(self, item):
        with open(ACTIVE, "w") as f:
            f.write(str(item.representedObject()) + "\n")
        self.update_title()
