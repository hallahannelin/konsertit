"""Draws the app icons (docs/icon-192.png, docs/icon-512.png)."""
from PIL import Image, ImageDraw

def icon(n):
    s = 4 * n
    im = Image.new("RGB", (s, s), "#7a2e2e")
    d = ImageDraw.Draw(im)
    c, u = "#faf6f0", s / 100
    d.ellipse([28*u, 60*u, 44*u, 72*u], fill=c)
    d.ellipse([56*u, 54*u, 72*u, 66*u], fill=c)
    d.rectangle([40*u, 30*u, 44*u, 66*u], fill=c)
    d.rectangle([68*u, 24*u, 72*u, 60*u], fill=c)
    d.polygon([(40*u, 30*u), (72*u, 24*u), (72*u, 32*u), (40*u, 38*u)], fill=c)
    im.resize((n, n), Image.LANCZOS).save(f"docs/icon-{n}.png")

# The app icon is your own design: docs/icon-512.png is uploaded directly,
# and the small docs/icon-192.png is made from it here.
Image.open("docs/icon-512.png").convert("RGB").resize((192, 192), Image.LANCZOS).save("docs/icon-192.png")

# Small status-bar icon for notifications: white note on transparent background
# (Android shows only the shape of this one, so it must not have a background).
s = 384
im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
c, u = (255, 255, 255, 255), s / 100
d.ellipse([18*u, 66*u, 40*u, 82*u], fill=c)
d.ellipse([58*u, 58*u, 80*u, 74*u], fill=c)
d.rectangle([35*u, 22*u, 40*u, 74*u], fill=c)
d.rectangle([75*u, 14*u, 80*u, 66*u], fill=c)
d.polygon([(35*u, 22*u), (80*u, 14*u), (80*u, 26*u), (35*u, 34*u)], fill=c)
im.resize((96, 96), Image.LANCZOS).save("docs/badge-96.png")
