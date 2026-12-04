"""
Rebrand Frappe LMS -> theunfinished.space

Generates logo/favicon/banner/splash PNGs with Pillow, saves them as File
docs, and updates Website Settings + System Settings.

Run inside backend container:
  cd /home/frappe/frappe-bench/sites && ../env/bin/python /tmp/brand_lms.py
"""

import io
import os
import frappe
from frappe.utils.file_manager import save_file

BENCH = "/home/frappe/frappe-bench"
SITE = "localhost"
BRAND = "theunfinished.space"
ACCENT = (79, 70, 229)        # indigo-600
ACCENT_2 = (124, 58, 237)     # violet-600
INK = (17, 24, 39)            # gray-900
MUTED = (107, 114, 128)       # gray-500
WHITE = (255, 255, 255)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
F_REG = os.path.join(FONT_DIR, "DejaVuSans.ttf")
F_BOLD = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")

frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")


def font(path, size):
    from PIL import ImageFont
    return ImageFont.truetype(path, size)


def text_width(draw, txt, f):
    return draw.textlength(txt, font=f)


def make_logo_png():
    """Horizontal wordmark: 'theunfinished' ink + '.space' accent, transparent."""
    from PIL import Image, ImageDraw
    W, H = 560, 140
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f_main = font(F_BOLD, 64)
    f_tld = font(F_BOLD, 64)
    main = "theunfinished"
    tld = ".space"
    w1 = text_width(d, main, f_main)
    w2 = text_width(d, tld, f_tld)
    total = w1 + w2
    x = (W - total) / 2
    y = (H - 64) / 2 - 8
    d.text((x, y), main, font=f_main, fill=INK + (255,))
    d.text((x + w1, y), tld, font=f_tld, fill=ACCENT + (255,))
    # small "unfinished" dot motif above the tld dot — an open ring
    cx = x + w1 + text_width(d, ".", f_tld) / 2
    cy = y - 6
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=ACCENT + (255,), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_favicon_png():
    """64x64: dark rounded square + accent open ring (the 'unfinished' dot)."""
    from PIL import Image, ImageDraw
    S = 64
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, S - 4, S - 4], radius=14, fill=INK + (255,))
    cx = cy = S / 2
    d.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], outline=ACCENT + (255,), width=5)
    # gap at top -> 'unfinished' ring; solid accent dot offset
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=ACCENT_2 + (255,))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_splash_png():
    """Login page banner: gradient + wordmark + tagline."""
    from PIL import Image, ImageDraw
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    # diagonal gradient indigo -> violet
    for y in range(H):
        t = y / H
        r = int(INK[0] * (1 - t) + 45 * t)
        g = int(INK[1] * (1 - t) + 30 * t)
        b = int(INK[2] * (1 - t) + 180 * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    f_big = font(F_BOLD, 96)
    f_mid = font(F_REG, 44)
    f_small = font(F_REG, 30)
    brand = "theunfinished.space"
    bw = text_width(d, brand, f_big)
    d.text(((W - bw) / 2, H / 2 - 140), brand, font=f_big, fill=WHITE)
    tag = "Learn. Build. Grow."
    tw = text_width(d, tag, f_mid)
    d.text(((W - tw) / 2, H / 2 - 20), tag, font=f_mid, fill=(199, 210, 254))
    sub = "Project-based courses, live cohorts and verified certificates"
    sw = text_width(d, sub, f_small)
    d.text(((W - sw) / 2, H / 2 + 50), sub, font=f_small, fill=(165, 180, 252))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_banner_png():
    """Footer/social banner 1200x300 with wordmark."""
    from PIL import Image, ImageDraw
    W, H = 1200, 300
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    # subtle horizontal gradient
    for x in range(W):
        t = x / W
        r = int(24 * (1 - t) + 55 * t)
        g = int(30 * (1 - t) + 40 * t)
        b = int(60 * (1 - t) + 160 * t)
        d.line([(x, 0), (x, H)], fill=(r, g, b))
    f = font(F_BOLD, 72)
    brand = "theunfinished.space"
    bw = text_width(d, brand, f)
    d.text(((W - bw) / 2, H / 2 - 50), brand, font=f, fill=WHITE)
    f2 = font(F_REG, 30)
    tag = "Learn. Build. Grow."
    tw = text_width(d, tag, f2)
    d.text(((W - tw) / 2, H / 2 + 50), tag, font=f2, fill=(165, 180, 252))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def upload(fname, content, folder="Home"):
    existing = frappe.db.get_value("File", {"file_name": fname, "is_private": 0}, "file_url")
    if existing:
        print(f"  file exists: {fname} -> {existing}")
        return existing
    doc = save_file(fname, content, "Website Settings", "Website Settings",
                    folder=folder, is_private=0)
    frappe.db.commit()
    print(f"  uploaded: {fname} -> {doc.file_url}")
    return doc.file_url


def set_single(doctype, field, value):
    frappe.db.set_value(doctype, doctype, field, value, update_modified=False)


def main():
    print("== Generating brand assets ==")
    logo_url = upload("theunfinished-logo.png", make_logo_png())
    favicon_url = upload("theunfinished-favicon.png", make_favicon_png())
    splash_url = upload("theunfinished-splash.png", make_splash_png())
    banner_url = upload("theunfinished-banner.png", make_banner_png())

    print("== Website Settings ==")
    ws = frappe.get_single("Website Settings")
    ws.app_name = BRAND
    ws.app_logo = logo_url
    ws.brand_html = (
        f'<img src="{logo_url}" alt="{BRAND}" '
        'style="height:36px;width:auto;display:inline-block;vertical-align:middle;" />'
    )
    ws.banner_image = banner_url
    ws.footer_logo = logo_url
    ws.favicon = favicon_url
    ws.splash_image = splash_url
    ws.title_prefix = BRAND
    ws.home_page = "/lms"
    ws.copyright = f"© {frappe.utils.getdate(frappe.utils.today()).year} {BRAND}"
    ws.footer_powered = ""
    ws.save(ignore_permissions=True)
    frappe.db.commit()
    print("  website settings updated")

    print("== System Settings ==")
    ss = frappe.get_single("System Settings")
    ss.app_name = BRAND
    ss.save(ignore_permissions=True)
    frappe.db.commit()
    print("  system settings updated")

    print("\nDone. Brand:", BRAND)
    print("logo:", logo_url)
    print("favicon:", favicon_url)


try:
    main()
except Exception:
    frappe.db.rollback()
    import traceback
    traceback.print_exc()
    raise
finally:
    frappe.destroy()
