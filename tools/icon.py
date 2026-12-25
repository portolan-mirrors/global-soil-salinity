"""Draw the catalog icon: the five ECe class colours (FAO Soils Bulletin 39,
Table 10, non saline to very strongly saline) as five vertical bars. It is not
a logo of the author or FAO, which this mirror does not use.

    python tools/icon.py      # writes catalog/_assets/icon.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layers  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
SIZE, GAP = 256, 8


def main() -> None:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    classes = layers.VARIABLES["ECe"]["classes"]
    width = (SIZE - (len(classes) + 1) * GAP) // len(classes)
    for i, c in enumerate(classes):
        x = GAP + i * (width + GAP)
        top = SIZE - GAP - (i + 1) * (SIZE - 2 * GAP) // len(classes)
        draw.rounded_rectangle([x, top, x + width, SIZE - GAP], radius=10, fill=c[4],
                               outline="#5b5b5b", width=2)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, optimize=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
