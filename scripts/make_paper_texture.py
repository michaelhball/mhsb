# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pillow"]
# ///
"""Write the two images that give the site background its paper look.

Run from the repository root:

    uv run scripts/make_paper_texture.py

Both images are mostly transparent and repeat without a visible seam. The `paper` mixin in
app/static/scss/_vars.scss lays them over the background colour.

    app/static/images/paper-grain.png   fine grain
    app/static/images/paper-flecks.png  sparse darker flecks

The constants below set how strong each one is. A fixed random seed makes every run write the same files.
"""

from pathlib import Path

import numpy as np
from PIL import Image

OUT_DIR = Path(__file__).resolve().parent.parent / "app" / "static" / "images"

GRAIN_SIZE = 160  # width and height of the grain image in pixels
GRAIN_STRENGTH = 4  # opacity of a typical grain pixel, on the 0 to 255 scale
FLECK_SIZE = 512  # width and height of the fleck image in pixels
FLECK_COUNT = 220  # number of flecks in the fleck image
FLECK_STRENGTH = 30  # opacity of the darkest fleck, on the 0 to 255 scale
INK = (84, 66, 40)  # colour of the dark grain pixels and of the flecks
LEVELS = 32  # number of opacity steps per colour in the palette


def blur(field: np.ndarray, sigma: float) -> np.ndarray:
    """Blur a square image with a Gaussian that wraps around the edges, so the image repeats without a seam."""
    freq = np.fft.fftfreq(field.shape[0])
    kernel = np.exp(-2 * (np.pi * sigma) ** 2 * (freq[:, None] ** 2 + freq[None, :] ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(field) * kernel))


def save(ink_opacity: np.ndarray, white_opacity: np.ndarray, path: Path) -> None:
    """Save a palette image. Palette entry i is ink at opacity i, and entry LEVELS + i is white at opacity i."""
    ink = np.clip(np.round(ink_opacity), 0, LEVELS - 1).astype(np.uint8)
    white = np.clip(np.round(white_opacity), 0, LEVELS - 1).astype(np.uint8)
    image = Image.fromarray(np.where(ink >= white, ink, LEVELS + white).astype(np.uint8), "P")
    image.putpalette(list(INK) * LEVELS + [255, 255, 255] * LEVELS)
    image.save(path, optimize=True, transparency=bytes(list(range(LEVELS)) * 2))


def main() -> None:
    rng = np.random.default_rng(7)

    grain = blur(rng.normal(size=(GRAIN_SIZE, GRAIN_SIZE)), 0.45)
    grain /= grain.std()
    # Pixels above the average get a little ink and pixels below it get a little white.
    ink, white = np.clip(grain, 0, None) * GRAIN_STRENGTH, np.clip(-grain, 0, None) * GRAIN_STRENGTH
    save(ink, white, OUT_DIR / "paper-grain.png")

    points = np.zeros((FLECK_SIZE, FLECK_SIZE))
    rows, columns = rng.integers(0, FLECK_SIZE, FLECK_COUNT), rng.integers(0, FLECK_SIZE, FLECK_COUNT)
    points[rows, columns] = rng.uniform(0.3, 1.0, FLECK_COUNT)
    flecks = blur(points, 0.7)
    flecks /= flecks.max()
    save(flecks * FLECK_STRENGTH, np.zeros_like(flecks), OUT_DIR / "paper-flecks.png")


if __name__ == "__main__":
    main()
