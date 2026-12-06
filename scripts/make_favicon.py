# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "shapely"]
# ///
"""Write the site's icon files from one drawing of the mark: a bunny's head with one ear standing and one folded.

Run from the repository root:

    uv run scripts/make_favicon.py

The mark fills a square 100 units wide. The head is the top of an oval ring, tilted a little clockwise and cut off
by the bottom edge. The left ear stands. The right ear reaches the top edge and folds over there. Thin gaps
separate the ears from the ring and the folded tip from the ear under it.

    app/static/favicon.svg           the mark in black, or in white when the browser shows a dark theme
    app/static/favicon.ico           black on white at 16, 32, and 48 pixels, for browsers that cannot show the SVG
    app/static/apple-touch-icon.png  black on white at 180 pixels, for the home screen of Apple devices
    app/templates/mark.svg           the mark as an inline SVG for pages, in the colour of the text around it

A page shows the mark with {% include 'mark.svg' %} and sets its size on the class `mark`.
"""

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw
from shapely import affinity
from shapely.geometry import box, Polygon
from shapely.geometry.base import BaseGeometry

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"
TEMPLATES = Path(__file__).resolve().parent.parent / "app" / "templates"

HEAD_CENTRE = (45, 111)  # below the bottom edge, so only the top of the ring shows
HEAD_RADII = (41, 33)  # across and down, before the tilt
HEAD_TILT = 8  # degrees clockwise; the ears tilt with the head
RING_WEIGHT = 6

EAR_SPREAD = 13  # degrees between the top of the ring and each ear's base
EAR_WIDTH = 17
EAR_TIPS = ((27, 6), (74, -36))  # left tip and right tip before the tilt; the right tip lies beyond the top edge
FOLD_HEIGHT = 6.5  # the right ear folds where its centre line reaches this height
CREASE = 2  # angle of the crease, in degrees clockwise from horizontal

EAR_GAP = 1.7  # gap between the ears and the ring
FOLD_GAP = 1.3  # gap between the folded tip and the ear under it

SUPERSAMPLE = 8  # the raster images are drawn this many times larger, then scaled down


def rotated(x: float, y: float, degrees: float, cx: float, cy: float) -> tuple[float, float]:
    """Turn a point clockwise on screen about (cx, cy)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c


class Ear:
    """One ear: a gently curved centre line from base to tip, with a width that swells and then rounds off.

    `bend` bows the centre line sideways, and `lean` puts more of the width on one side of it.
    """

    BASE = 0.46  # width at the base, as a share of the full width
    BELLY = 0.6  # share of the length at which the ear is widest

    def __init__(self, base: tuple[float, float], tip: tuple[float, float], bend: float, lean: float) -> None:
        (self.bx, self.by), (self.tx, self.ty) = base, tip
        self.lean = lean
        length = math.hypot(self.tx - self.bx, self.ty - self.by)
        ux, uy = (self.tx - self.bx) / length, (self.ty - self.by) / length
        self.cx = (self.bx + self.tx) / 2 - uy * bend * length
        self.cy = (self.by + self.ty) / 2 + ux * bend * length

    def point(self, t: float) -> tuple[float, float]:
        a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t**2
        return a * self.bx + b * self.cx + c * self.tx, a * self.by + b * self.cy + c * self.ty

    def normal(self, t: float) -> tuple[float, float]:
        dx = 2 * (1 - t) * (self.cx - self.bx) + 2 * t * (self.tx - self.cx)
        dy = 2 * (1 - t) * (self.cy - self.by) + 2 * t * (self.ty - self.cy)
        size = math.hypot(dx, dy)
        return -dy / size, dx / size

    def t_at_height(self, y: float) -> float:
        """Return how far along the ear its centre line reaches the height y."""
        return next((i / 1000 for i in range(1001) if self.point(i / 1000)[1] <= y), 1.0)

    def shape(self) -> Polygon:
        shares = [self.BELLY * k / 22 for k in range(22)]
        shares += [self.BELLY + (1 - self.BELLY) * math.sin(k / 30 * math.pi / 2) for k in range(31)]
        left, right = [], []
        for u in shares:
            if u <= self.BELLY:
                swell = self.BASE + (1 - self.BASE) * math.sin(u / self.BELLY * math.pi / 2)
            else:
                swell = max(0.0, 1 - ((u - self.BELLY) / (1 - self.BELLY)) ** 2.6) ** 0.5
            (x, y), (nx, ny) = self.point(u), self.normal(u)
            half_left = EAR_WIDTH / 2 * swell * (1 + self.lean)
            half_right = EAR_WIDTH / 2 * swell * (1 - self.lean)
            left.append((x + nx * half_left, y + ny * half_left))
            right.append((x - nx * half_right, y - ny * half_right))
        return Polygon(left + right[::-1]).buffer(0)


def head_point(phi: float, offset: float = 0.0) -> tuple[float, float]:
    """Return the point on the ring's centre line at the angle phi, moved `offset` units out of the ring."""
    cx, cy = HEAD_CENTRE
    rx, ry = HEAD_RADII

    def centre(angle: float) -> tuple[float, float]:
        return rotated(cx + rx * math.cos(angle), cy + ry * math.sin(angle), HEAD_TILT, cx, cy)

    (x, y), (x0, y0), (x1, y1) = centre(phi), centre(phi - 1e-4), centre(phi + 1e-4)
    size = math.hypot(x1 - x0, y1 - y0)
    return x + (y1 - y0) / size * offset, y - (x1 - x0) / size * offset


def head_outline(offset: float) -> Polygon:
    return Polygon([head_point(2 * math.pi * k / 360, offset) for k in range(360)])


def mirrored(shape: BaseGeometry, px: float, py: float, degrees: float) -> BaseGeometry:
    """Mirror a shape across the line through (px, py) at the given angle."""
    dx, dy = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    a, b, d = 2 * dx * dx - 1, 2 * dx * dy, 2 * dy * dy - 1
    return affinity.affine_transform(shape, [a, b, b, d, px - (a * px + b * py), py - (b * px + d * py)])


def half_plane(px: float, py: float, degrees: float, towards: tuple[float, float]) -> Polygon:
    """Return the half of the drawing on the side of the line through (px, py) that holds the point `towards`."""
    dx, dy = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    mx, my = -dy, dx
    if (towards[0] - px) * mx + (towards[1] - py) * my < 0:
        mx, my = -mx, -my
    far = 300
    return Polygon(
        [
            (px - dx * far, py - dy * far),
            (px + dx * far, py + dy * far),
            (px + dx * far + mx * far, py + dy * far + my * far),
            (px - dx * far + mx * far, py - dy * far + my * far),
        ]
    )


def mark() -> BaseGeometry:
    """Return the ink of the mark as one shape in the 100-unit square."""
    cx, cy = HEAD_CENTRE
    ring = head_outline(RING_WEIGHT / 2).difference(head_outline(-RING_WEIGHT / 2))

    def ear_base(degrees: float) -> tuple[float, float]:
        # Each ear starts under the ring, so the ring hides the ear's base.
        return head_point(math.radians(degrees - 90), -8)

    left = Ear(ear_base(-EAR_SPREAD), rotated(*EAR_TIPS[0], HEAD_TILT, cx, cy), bend=-0.035, lean=-0.12)
    right = Ear(ear_base(EAR_SPREAD), rotated(*EAR_TIPS[1], HEAD_TILT, cx, cy), bend=0.03, lean=0.12)

    px, py = right.point(right.t_at_height(FOLD_HEIGHT))
    tip_side = half_plane(px, py, CREASE, (right.tx, right.ty))
    standing_part = right.shape().difference(tip_side)
    folded_tip = mirrored(right.shape().intersection(tip_side), px, py, CREASE)

    ears = left.shape().union(standing_part).difference(folded_tip.buffer(FOLD_GAP)).union(folded_tip)
    ears = ears.difference(head_outline(RING_WEIGHT / 2 + EAR_GAP))
    return ring.union(ears).intersection(box(0, 0, 100, 100)).simplify(0.02)


def polygons(shape: BaseGeometry) -> list[Polygon]:
    return list(getattr(shape, "geoms", [shape]))


def path_data(shape: BaseGeometry) -> str:
    rings = [ring for polygon in polygons(shape) for ring in (polygon.exterior, *polygon.interiors)]
    return "".join("M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in ring.coords[:-1]) + "Z" for ring in rings)


def svg(shape: BaseGeometry) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        "<style>path{fill:#000}@media (prefers-color-scheme:dark){path{fill:#fff}}</style>"
        f'<path fill-rule="evenodd" d="{path_data(shape)}"/></svg>\n'
    )


def inline_svg(shape: BaseGeometry) -> str:
    # Screen readers skip the mark, because the text beside it says what the page is.
    return (
        '<svg class="mark" viewBox="0 0 100 100" fill="currentColor" aria-hidden="true" focusable="false">'
        f'<path fill-rule="evenodd" d="{path_data(shape)}"/></svg>\n'
    )


def raster(shape: BaseGeometry, size: int) -> Image.Image:
    """Draw the mark in black on white, `size` pixels square."""
    big = size * SUPERSAMPLE
    ink = Image.new("L", (big, big), 0)
    for polygon in polygons(shape):
        layer = Image.new("L", (big, big), 0)
        draw = ImageDraw.Draw(layer)
        draw.polygon([(x * big / 100, y * big / 100) for x, y in polygon.exterior.coords], fill=255)
        for interior in polygon.interiors:
            draw.polygon([(x * big / 100, y * big / 100) for x, y in interior.coords], fill=0)
        ink = ImageChops.lighter(ink, layer)
    coverage = ink.resize((size, size), Image.Resampling.BOX)
    return Image.composite(Image.new("RGB", (size, size), "black"), Image.new("RGB", (size, size), "white"), coverage)


def main() -> None:
    shape = mark()
    (STATIC / "favicon.svg").write_text(svg(shape))
    icons = {size: raster(shape, size) for size in (16, 32, 48)}
    icons[48].save(
        STATIC / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)], append_images=[icons[16], icons[32]]
    )
    raster(shape, 180).save(STATIC / "apple-touch-icon.png", optimize=True)
    (TEMPLATES / "mark.svg").write_text(inline_svg(shape))
    for path in (
        STATIC / "favicon.svg",
        STATIC / "favicon.ico",
        STATIC / "apple-touch-icon.png",
        TEMPLATES / "mark.svg",
    ):
        print(f"wrote {path.relative_to(STATIC.parent.parent)} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
