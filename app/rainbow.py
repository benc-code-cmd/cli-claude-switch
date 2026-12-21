"""Rotating rainbow ring (Core Animation: conic gradient masked to a border) for the switch button."""
import math
import objc
from AppKit import NSColor, NSView, NSWorkspace
from Foundation import NSMakeRect
from Quartz import (CAGradientLayer, CAShapeLayer, CABasicAnimation, CAMediaTimingFunction,
                    CGPathAddRoundedRect, CGPathCreateMutable, CGRectMake,
                    kCAFillRuleEvenOdd, kCAMediaTimingFunctionLinear)


class RingView(NSView):
    """Shows only a spinning rainbow border; never intercepts clicks; rebuilds itself when resized."""
    border, radius, seconds = 2.5, 11, 3.0

    def hitTest_(self, point):
        return None  # clicks go to the views underneath

    def setFrameSize_(self, size):
        objc.super(RingView, self).setFrameSize_(size)
        self.rebuild()

    @objc.python_method
    def rebuild(self):
        w, h = self.frame().size.width, self.frame().size.height
        if w < 10 or h < 10:
            return
        self.setWantsLayer_(True)
        root = self.layer()
        for sub in list(root.sublayers() or []):
            sub.removeFromSuperlayer()
        s = math.hypot(w, h)  # square big enough to cover the rect at any rotation
        g = CAGradientLayer.layer()
        g.setType_("conic")
        g.setFrame_(CGRectMake((w - s) / 2, (h - s) / 2, s, s))
        g.setColors_([NSColor.colorWithCalibratedHue_saturation_brightness_alpha_(i / 12.0, 0.85, 1.0, 1.0).CGColor()
                      for i in range(13)])
        g.setStartPoint_((0.5, 0.5))
        g.setEndPoint_((0.5, 0.0))
        anim = CABasicAnimation.animationWithKeyPath_("transform.rotation.z")
        anim.setFromValue_(0.0)
        anim.setToValue_(-2 * math.pi)
        anim.setDuration_(self.seconds)
        anim.setRepeatCount_(1e9)
        anim.setTimingFunction_(CAMediaTimingFunction.functionWithName_(kCAMediaTimingFunctionLinear))
        if not NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion():
            g.addAnimation_forKey_(anim, "spin")  # honour « Reduce motion »: static ring instead
        root.addSublayer_(g)
        b, r = self.border, self.radius
        mask = CAShapeLayer.layer()
        mask.setFrame_(CGRectMake(0, 0, w, h))
        path = CGPathCreateMutable()
        CGPathAddRoundedRect(path, None, CGRectMake(0, 0, w, h), r, r)
        CGPathAddRoundedRect(path, None, CGRectMake(b, b, w - 2 * b, h - 2 * b), max(r - b, 0), max(r - b, 0))
        mask.setPath_(path)
        mask.setFillRule_(kCAFillRuleEvenOdd)
        root.setMask_(mask)


def rainbow_ring(x, y, w, h, border=2.5, radius=11, seconds=3.0):
    v = RingView.alloc().initWithFrame_(NSMakeRect(x, y, w, h))
    v.border, v.radius, v.seconds = border, radius, seconds
    v.rebuild()
    return v
