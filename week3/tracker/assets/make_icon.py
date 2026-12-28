"""Draw the application icon (assets/icon.ico): a wallet on the accent green.

Run with any environment that has Pillow: python assets/make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
GREEN, PALE, WHITE = "#245C46", "#BFD8CC", "#FFFFFF"

image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((32, 32, SIZE - 32, SIZE - 32), radius=220, fill=GREEN)
draw.rounded_rectangle((216, 232, 736, 480), radius=64, fill=PALE)      # flap
draw.rounded_rectangle((192, 320, 832, 800), radius=80, fill=WHITE)     # wallet
draw.rounded_rectangle((616, 480, 872, 648), radius=60, fill=GREEN)     # clasp
draw.rounded_rectangle((640, 504, 848, 624), radius=44, fill=PALE)
draw.ellipse((668, 536, 724, 592), fill=GREEN)

image.save(Path(__file__).with_name("icon.ico"),
           sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
