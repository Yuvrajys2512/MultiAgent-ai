"""Generate the JARVIS app icon: a glowing cyan arc-reactor ring.

Run once (then `npx tauri icon src-tauri/icon-src/icon.png` regenerates all
platform sizes into src-tauri/icons/):

    ..\\..\\backend\\.venv\\Scripts\\python make_icon.py
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SIZE = 1024
C = SIZE // 2
CYAN = (0, 217, 255)

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Dark core disc so the icon reads on light backgrounds too.
draw.ellipse([C - 430, C - 430, C + 430, C + 430], fill=(4, 12, 24, 255))

# Glow layer: blurred thick ring underneath the crisp one.
glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([C - 350, C - 350, C + 350, C + 350], outline=CYAN + (255,), width=70)
gd.ellipse([C - 150, C - 150, C + 150, C + 150], fill=CYAN + (220,))
glow = glow.filter(ImageFilter.GaussianBlur(48))
img.alpha_composite(glow)

# Crisp reactor ring + bright core.
draw.ellipse([C - 350, C - 350, C + 350, C + 350], outline=CYAN + (255,), width=34)
draw.ellipse([C - 130, C - 130, C + 130, C + 130], fill=(190, 245, 255, 255))
draw.ellipse([C - 130, C - 130, C + 130, C + 130], outline=CYAN + (255,), width=10)

# Segment ticks between core and ring (the arc-reactor coil look).
for i in range(10):
    a = math.tau * i / 10 - math.pi / 2
    x1, y1 = C + 190 * math.cos(a), C + 190 * math.sin(a)
    x2, y2 = C + 290 * math.cos(a), C + 290 * math.sin(a)
    draw.line([x1, y1, x2, y2], fill=CYAN + (235,), width=26)

img.save(Path(__file__).with_name("icon.png"))
print("wrote icon.png")
