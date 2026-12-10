"""Assemble the English page: template.html + style.css + data2.json + credits -> ../../obenseuer-dashboard.html"""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))   # folder that holds the .html pages
t = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
css = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
cred = json.load(open(os.path.join(HERE, 'credits.json'), encoding='utf-8'))['en']
d = open(os.path.join(HERE, 'data2.json'), encoding='utf-8').read()
GV = json.loads(d).get('feat', {}).get('version', {}).get('v') or '0.5.19'   # game version from the game files; replaces the literal in the page text
t = t.replace('0.5.19', GV)
d = d.replace('</', '<' + chr(92) + '/')
from lootn import lootn
t = t.replace('/*LOOTN*/', lootn())
open(os.path.join(ROOT, 'obenseuer-dashboard.html'), 'w', encoding='utf-8').write(t.replace('/*CSS*/', css).replace('/*DATA*/', d).replace('<!--CREDITS-->', cred))
print('ok')
