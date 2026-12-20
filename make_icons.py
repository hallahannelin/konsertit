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

icon(192)
icon(512)
