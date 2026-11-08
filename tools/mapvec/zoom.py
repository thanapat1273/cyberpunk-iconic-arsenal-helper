"""Render a zoomed crop: python -I zoom.py <mapvecDir> <locations.json> <out.png> cx cy size_m px [only,ids] [skip,ids]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview as P

out, cx, cy, size, px = sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]), int(sys.argv[7])
only = tuple(sys.argv[8].split(',')) if len(sys.argv) > 8 and sys.argv[8] != '-' else None
skip = tuple(sys.argv[9].split(',')) if len(sys.argv) > 9 else ()
bbox = (cx - size / 2, cx + size / 2, cy - size / 2, cy + size / 2)
img = P.render(bbox, px, px, ss=2, only=only, skip=skip)
P.dots(img, bbox, 5).save(out)
