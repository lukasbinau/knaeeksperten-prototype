"""Composite transparent renders onto the site's warm background in a grid.
python -I 3d/blender/contact.py out.jpg cols file1.png file2.png ...
"""
import sys
from PIL import Image

out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = [Image.open(f).convert("RGBA") for f in files]
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
c = Image.new("RGBA", (w * cols, h * rows), (242, 233, 221, 255))
for i, im in enumerate(ims):
    c.alpha_composite(im, ((i % cols) * w, (i // cols) * h))
c.convert("RGB").save(out, quality=86)
