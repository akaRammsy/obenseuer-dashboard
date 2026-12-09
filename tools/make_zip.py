"""Pack the dashboard (all languages) with icons, maps, map library, font, readmes and this tools folder.
Writes the zip AND the same files unpacked to obenseuer/Obenseuer-dovidnyk/ (for quick checks without unzipping).
Run from anywhere: python -I make_zip.py (paths are relative to this script)"""
import os, zipfile, shutil, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = f'{ROOT}/obenseuer/Obenseuer-dovidnyk-UA.zip'
TOP = 'Obenseuer-dovidnyk/'
UNPACKED = f'{ROOT}/obenseuer/{TOP}'
files = [('obenseuer-dashboard-uk.html', TOP + 'obenseuer-dashboard-uk.html'), ('obenseuer-dashboard.html', TOP + 'obenseuer-dashboard.html'), ('obenseuer-dashboard-fi.html', TOP + 'obenseuer-dashboard-fi.html'),
         ('obenseuer/PROCHYTAI.txt', TOP + 'PROCHYTAI.txt'), ('obenseuer/README_EN.txt', TOP + 'README_EN.txt')]
for sub in ['icons', 'maps', 'lib', 'fonts', 'tools', 'live', 'ua', 'blueprint']:
    for root, dirs, fs in os.walk(f'{ROOT}/obenseuer/{sub}'):
        dirs[:] = [d for d in dirs if d not in ('__pycache__', 'extracted', 'snapshots', 'discovery') and not (sub == 'tools' and os.path.normpath(root) == os.path.normpath(f'{ROOT}/obenseuer/tools') and d in ('extracted', 'snapshots', 'discovery'))]
        fs = [f for f in fs if not f.endswith(('.log', '.pyc'))]
        for f in fs:
            p = os.path.join(root, f)
            files.append((os.path.relpath(p, ROOT), TOP + os.path.relpath(p, ROOT).replace(os.sep, '/')))
if os.path.isdir(UNPACKED): shutil.rmtree(UNPACKED)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for src, dst in files:
        tgt = os.path.join(ROOT, 'obenseuer', dst)
        os.makedirs(os.path.dirname(tgt), exist_ok=True); shutil.copy2(f'{ROOT}/{src}', tgt)
        if src.endswith('.py'):   # strip local paths from the shipped scripts
            b = open(tgt, 'rb').read(); b = re.sub(re.escape(ROOT).replace(r'\\', r'[\\/]+').encode(), b'<project>', b); b = b.replace(b'F:\\Steam' + b'Library\\steamapps', b'C:\\Program Files (x86)\\Steam\\steamapps'); open(tgt, 'wb').write(b)
        z.write(tgt, dst)
z = zipfile.ZipFile(OUT)
print(OUT, len(z.namelist()), 'files', round(os.path.getsize(OUT) / 1e6, 1), 'MB', z.testzip() or 'zip OK')
print('unpacked copy:', UNPACKED)
