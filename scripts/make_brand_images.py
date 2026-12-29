#!/usr/bin/env python3
"""Draw the site icons and the social sharing image into assets/brand/.

Run once (the output is kept with the project); run again only to change the design.
Needs Pillow, and Google Chrome for the 1200x630 sharing image (it uses the site's own fonts).

Output: favicon.svg, favicon.ico, apple-touch-icon.png, icon-192.png, icon-512.png,
        icon-maskable-512.png, og-image.png
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402

OUT = os.path.join(ROOT, "assets", "brand")
GREEN, GOLD, CREAM = "#1f6f5c", "#d9ad5f", "#fbf8f1"


def star_points(cx, cy, r_out):
    """Eight-point star made of two overlapping squares (Rub el Hizb outline)."""
    r_in = r_out * math.cos(math.radians(45)) / math.cos(math.radians(22.5))
    pts = []
    for i in range(16):
        ang = math.radians(-90 + i * 22.5)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def icon(size, star_scale=0.40, rounded=True):
    big = size * 4  # draw large, then shrink for smooth edges
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, big - 1, big - 1], radius=big * 0.18, fill=GREEN)
    else:
        d.rectangle([0, 0, big, big], fill=GREEN)
    c = big / 2
    d.polygon(star_points(c, c, big * star_scale), fill=GOLD)
    d.ellipse([c - big * 0.15, c - big * 0.15, c + big * 0.15, c + big * 0.15], fill=GREEN)
    d.ellipse([c - big * 0.07, c - big * 0.07, c + big * 0.07, c + big * 0.07], fill=GOLD)
    return img.resize((size, size), Image.LANCZOS)


def svg_icon():
    pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in star_points(32, 32, 25.6))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            f'<rect width="64" height="64" rx="11.5" fill="{GREEN}"/>'
            f'<polygon points="{pts}" fill="{GOLD}"/>'
            f'<circle cx="32" cy="32" r="9.6" fill="{GREEN}"/><circle cx="32" cy="32" r="4.5" fill="{GOLD}"/></svg>\n')


def og_image(cfg, icon_path):
    fonts = os.path.join(ROOT, "assets", "fonts")
    page = f"""<!DOCTYPE html><html lang="ur" dir="rtl"><head><meta charset="utf-8"><style>
@font-face {{ font-family: A; src: url("file://{fonts}/Amiri-Regular.ttf"); }}
@font-face {{ font-family: Q; src: url("file://{fonts}/AmiriQuran-Regular.ttf"); }}
@font-face {{ font-family: N; src: url("file://{fonts}/NotoNastaliqUrdu-VF.ttf"); font-weight: 400 700; }}
html, body {{ margin: 0; width: 1200px; height: 630px; overflow: hidden; }}
body {{ background: {CREAM}; display: flex; align-items: center; gap: 56px; padding: 0 80px; box-sizing: border-box;
        border-bottom: 18px solid {GREEN}; }}
img {{ width: 250px; height: 250px; flex: none; }}
.t {{ flex: 1; }}
.ar {{ font-family: Q, A, serif; font-size: 84px; color: {GREEN}; line-height: 1.7; }}
.ur {{ font-family: N, serif; font-size: 46px; font-weight: 700; color: #1d1d1b; line-height: 2.5; margin-top: 18px; }}
.sub {{ font-family: N, serif; font-size: 27px; color: #6b6558; line-height: 2.1; }}
.en {{ font-family: Georgia, serif; font-size: 30px; color: #3b5b8a; direction: ltr; text-align: right; margin-top: 6px; }}
</style></head><body><img src="file://{icon_path}" alt=""><div class="t">
<div class="ar">فَهْمُ ٱلْقُرْآنِ</div>
<div class="ur">{cfg['site_name_ur']}</div>
<div class="sub">قرآن لفظ بہ لفظ · عربی گرامر اردو میں · قرآنی الفاظ · کتبِ حدیث · مفت</div>
<div class="en">{cfg['site_name_en']}</div>
</div></body></html>"""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        sys.exit("Google Chrome is needed for og-image.png")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "og.html")
        open(src, "w", encoding="utf-8").write(page)
        out = os.path.join(OUT, "og-image.png")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--force-device-scale-factor=1", "--window-size=1200,630", "--virtual-time-budget=5000",
                        f"--user-data-dir={tmp}/profile", f"--screenshot={out}", f"file://{src}"],
                       check=True, capture_output=True)
    img = Image.open(out)
    if img.size != (1200, 630):
        sys.exit(f"og-image.png came out {img.size}, expected 1200x630")
    img.convert("RGB").save(out, optimize=True)


def main():
    cfg = json.load(open(os.path.join(ROOT, "site_config.json"), encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "favicon.svg"), "w", encoding="utf-8").write(svg_icon())
    icon(512).save(os.path.join(OUT, "icon-512.png"), optimize=True)
    icon(192).save(os.path.join(OUT, "icon-192.png"), optimize=True)
    # iOS draws its own rounded corners and dislikes transparency: square, solid background
    icon(180, rounded=False).convert("RGB").save(os.path.join(OUT, "apple-touch-icon.png"), optimize=True)
    # maskable: the platform crops to a circle, so the star stays inside the central 80%
    icon(512, star_scale=0.30, rounded=False).convert("RGB").save(os.path.join(OUT, "icon-maskable-512.png"), optimize=True)
    icon(256).save(os.path.join(OUT, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    og_image(cfg, os.path.join(OUT, "icon-512.png"))
    print("brand images written to", OUT)


if __name__ == "__main__":
    main()
