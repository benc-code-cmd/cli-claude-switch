"""Launcher: floating Claude profile switch button."""
from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from PyObjCTools import AppHelper

from switch_button import SwitchPanel


def main():
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    ctl = SwitchPanel.alloc().init()  # noqa: F841 (kept alive by the run loop)
    AppHelper.runEventLoop()


if __name__ == "__main__":
    main()
