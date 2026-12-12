# Poly Haven(CC0)에서 바닥 텍스처를 받아 tex/ph/<id>/ 에 둔다. 한 번만 받으면 된다.
# 실행: python fetch.py
import os, json, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
ASSETS = {'herringbone_parquet': '2k'}
MAPS = {'Diffuse': 'diff', 'Rough': 'rough', 'nor_gl': 'nor_gl'}
UA = {'User-Agent': 'egowa-room-build'}
for aid, res in ASSETS.items():
    out = HERE + f'tex/ph/{aid}/'; os.makedirs(out, exist_ok=True)
    files = json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{aid}', headers=UA)))
    for key, short in MAPS.items():
        url = files[key][res]['jpg']['url']; dst = out + f'{aid}_{short}_{res}.jpg'
        if not os.path.exists(dst):
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA)) as r, open(dst, 'wb') as f: f.write(r.read())
        print(dst, os.path.getsize(dst))
