"""Link preview picture (og.png, 1200x630) for LinkedIn, Discord, Facebook etc.
A headless-Chrome screenshot of the built recipes page with a title band. Run after the pages are built;
writes obenseuer/pwa/og.png. Needs Chrome and Pillow (no downloads)."""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'obenseuer', 'pwa', 'og.png')
CHROME = next(p for p in [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'] if os.path.exists(p))
W, H = 1200, 630
page = 'file:///' + os.path.join(ROOT, 'obenseuer-dashboard.html').replace(chr(92), '/') + '#/recipes'
with tempfile.TemporaryDirectory() as td:
    shot = os.path.join(td, 's.png')
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={td}', f'--window-size={W},{H + 300}',
                    '--virtual-time-budget=6000', f'--screenshot={shot}', page], check=True, capture_output=True, timeout=120)
    im = Image.open(shot).convert('RGB').crop((0, 0, W, H))
d = ImageDraw.Draw(im, 'RGBA')
d.rectangle((0, H - 190, W, H), fill=(18, 20, 23, 245)); d.rectangle((0, H - 190, W, H - 186), fill=(232, 164, 24, 255))
def font(names, size):
    for n in names:
        try: return ImageFont.truetype(n, size)
        except OSError: pass
    return ImageFont.load_default()
big = font(['courbd.ttf', 'arialbd.ttf'], 54); small = font(['segoeui.ttf', 'arial.ttf'], 30)
d.text((48, H - 165), 'OBENSEUER FIELD GUIDE', font=big, fill=(240, 236, 226))
d.text((48, H - 92), 'Crafting profit · tenement upgrades · where to get everything', font=small, fill=(200, 196, 186))
d.text((48, H - 52), 'Free, in the browser · English · Українська · Suomi', font=small, fill=(232, 164, 24))
im.save(OUT, optimize=True); print(OUT, os.path.getsize(OUT) // 1024, 'KB')
