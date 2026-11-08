"""Render the vector map to the page's fallback picture (shown when WebGL isn't available).

usage: python -I fallback.py <mapvec.json> <out.webp>
1536 x 1536 px over the 16 km square centred on world (0, 0), north up (px = (X + 8000) * 0.096, py = (8000 - Y) * 0.096),
in the map's own layer colours, with the far-zoom metro only.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOC = os.path.join(HERE, '..', '..', 'data', 'locations', 'locations.json')   # preview loads it; not drawn here
mv, out = sys.argv[1], sys.argv[2]
sys.argv = ['preview.py', os.path.dirname(os.path.abspath(mv)), LOC, mv]   # preview reads its inputs from argv
sys.path.insert(0, HERE)
import preview as P

img = P.render(P.FULL, 1536, 1536, ss=2, skip=('metro_mid', 'metro_near'))
img.save(out, 'WEBP', quality=82, method=6)
print('%s: %d x %d, %d KB' % (out, img.size[0], img.size[1], os.path.getsize(out) // 1024))
