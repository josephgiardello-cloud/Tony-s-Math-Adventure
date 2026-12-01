"""One-time art pipeline for Tony's Math Adventure (dev only; needs Pillow + NumPy).

Usage:
    py tools/prepare_assets.py background SOURCE.png assets/backgrounds/<world-id>.jpg
    py tools/prepare_assets.py character  SOURCE.png assets/characters/<world-id>.png

Backgrounds are cover-cropped to 1920x1080. Characters keep their existing
transparency when the source has it; otherwise a plain white backdrop that
touches the image border is removed (white details inside the art stay opaque).
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FULL_HD = (1920, 1080)
WHITE_THRESHOLD = 232
CHARACTER_MAX_HEIGHT = 760


def prepare_background(source: str, target: str) -> None:
    image = Image.open(source).convert("RGB")
    scale = max(FULL_HD[0] / image.width, FULL_HD[1] / image.height)
    resized = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    left = (resized.width - FULL_HD[0]) // 2
    top = (resized.height - FULL_HD[1]) // 2
    resized.crop((left, top, left + FULL_HD[0], top + FULL_HD[1])).save(target, quality=90, optimize=True)


def _white_backdrop_alpha(image: Image.Image) -> Image.Image:
    rgb = np.asarray(image).astype(np.int16)
    whiteish = (rgb.min(axis=2) >= WHITE_THRESHOLD) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 18)
    mask = Image.fromarray(np.where(whiteish, 255, 0).astype(np.uint8))
    width, height = mask.size
    border = [(x, 0) for x in range(width)] + [(x, height - 1) for x in range(width)]
    border += [(0, y) for y in range(height)] + [(width - 1, y) for y in range(height)]
    for point in border:
        if mask.getpixel(point) == 255:
            ImageDraw.floodfill(mask, point, 128, thresh=0)
    alpha = Image.fromarray(np.where(np.asarray(mask) == 128, 0, 255).astype(np.uint8))
    return alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.1))


def prepare_character(source: str, target: str) -> None:
    original = Image.open(source)
    if original.mode == "RGBA" and original.getchannel("A").getextrema()[0] < 255:
        alpha = original.getchannel("A")
    else:
        alpha = _white_backdrop_alpha(original.convert("RGB"))

    # Zero hidden colour under transparent pixels so smoothscaling doesn't bleed halos.
    pixels = np.asarray(original.convert("RGBA")).copy()
    alpha_values = np.asarray(alpha)
    pixels[..., 3] = alpha_values
    pixels[alpha_values == 0, :3] = 0
    rgba = Image.fromarray(pixels)

    bbox = alpha.point(lambda value: 255 if value > 8 else 0).getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    if rgba.height > CHARACTER_MAX_HEIGHT:
        ratio = CHARACTER_MAX_HEIGHT / rgba.height
        rgba = rgba.resize((round(rgba.width * ratio), CHARACTER_MAX_HEIGHT), Image.LANCZOS)
    rgba.save(target, optimize=True)


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] not in {"background", "character"}:
        print(__doc__)
        return 2
    (prepare_background if argv[1] == "background" else prepare_character)(argv[2], argv[3])
    print(f"wrote {argv[3]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
