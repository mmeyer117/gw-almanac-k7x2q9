"""Build site logo + icons from the source brand images in assets/brand/.

    python scripts/make_brand_assets.py

- docs/icons/logo.png         full wordmark, cropped, transparent background
- docs/icons/favicon-32.png   browser tab icon (cream tile)
- docs/icons/apple-touch-icon.png, icon-192.png, icon-512.png (cream tile,
  padded so the mark survives Android's maskable crop)
"""
import os

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "assets", "brand")
OUT = os.path.join(ROOT, "docs", "icons")
CREAM = (246, 241, 230)  # matches --paper in style.css


def strip_jpeg_metadata(path):
    """Remove every metadata segment from a JPEG in place, without touching
    the picture data: EXIF/XMP (APP1), ICC (APP2), content credentials /
    C2PA (APP11), IPTC (APP13), comments, and anything after end-of-image.
    Keeps only the JFIF header (APP0), the Adobe color marker (APP14) and
    the codec tables. Returns the number of bytes removed."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        return 0
    out = bytearray(b"\xff\xd8")
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xDA:  # start of scan: the rest is picture data
            end = data.rfind(b"\xff\xd9")
            out += data[i:end + 2] if end > i else data[i:]
            break
        length = int.from_bytes(data[i + 2:i + 4], "big")
        is_app = 0xE0 <= marker <= 0xEF
        keep = (not is_app and marker != 0xFE) or marker in (0xE0, 0xEE)
        if keep:
            out += data[i:i + 2 + length]
        i += 2 + length
    removed = len(data) - len(out)
    if removed:
        with open(path, "wb") as f:
            f.write(out)
    return removed


def background_color(img):
    """Most common color — the paper. (Corners are darker from a vignette.)"""
    small = img.resize((200, int(200 * img.height / img.width)))
    counts = {}
    raw = small.tobytes()
    for px in zip(raw[0::3], raw[1::3], raw[2::3]):
        key = tuple(c // 4 * 4 for c in px[:3])
        counts[key] = counts.get(key, 0) + 1
    return max(counts, key=counts.get)


def to_transparent(img):
    """Alpha from distance to the paper-colored background (soft edges, so
    JPEG noise and the faint vignette disappear)."""
    img = img.convert("RGB")
    bg = background_color(img)
    out = Image.new("RGBA", img.size)
    src, dst = img.load(), out.load()
    lo, hi = 45, 110  # distance below lo = fully transparent, above hi = opaque
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b = src[x, y]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            a = 0 if d <= lo else 255 if d >= hi else int(255 * (d - lo) / (hi - lo))
            dst[x, y] = (r, g, b, a)
    return out


def crop_to_content(img, pad_frac=0.04):
    bbox = img.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
    img = img.crop(bbox)
    pad = int(max(img.size) * pad_frac)
    canvas = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(img, (pad, pad))
    return canvas


def square_tile(mark, size, fill_frac):
    """Mark centered on a cream square, scaled to fill_frac of the side."""
    tile = Image.new("RGBA", (size, size), CREAM + (255,))
    scale = fill_frac * size / max(mark.size)
    m = mark.resize((max(1, int(mark.width * scale)), max(1, int(mark.height * scale))), Image.LANCZOS)
    tile.paste(m, ((size - m.width) // 2, (size - m.height) // 2), m)
    return tile


def main():
    os.makedirs(OUT, exist_ok=True)

    # Privacy: source art must never carry embedded metadata into the repo.
    for name in sorted(os.listdir(SRC)):
        if name.lower().endswith((".jpg", ".jpeg")):
            removed = strip_jpeg_metadata(os.path.join(SRC, name))
            print(f"{name}: {'removed ' + str(removed) + ' bytes of metadata' if removed else 'no metadata'}")

    logo = crop_to_content(to_transparent(Image.open(os.path.join(SRC, "logo-full.jpg"))))

    # Header logo (the only one the site uses): navy lettering -> paper
    # cream so it reads on the dark masthead; gold untouched. Recolored at
    # full size, then scaled to 3x its largest on-screen height (96px).
    dark = logo.copy()
    px = dark.load()
    for y in range(dark.height):
        for x in range(dark.width):
            r, g, b, a = px[x, y]
            if a and b > r:  # navy (and its anti-aliased edges); gold has r > b
                px[x, y] = CREAM + (a,)
    dark.thumbnail((10000, 288), Image.LANCZOS)
    dark.save(os.path.join(OUT, "logo-dark.png"), optimize=True)
    print("logo-dark.png", dark.size)

    mark = crop_to_content(to_transparent(Image.open(os.path.join(SRC, "logo-mark.jpg"))), pad_frac=0)
    for name, size, fill in [("favicon-32.png", 32, 0.9), ("apple-touch-icon.png", 180, 0.72),
                             ("icon-192.png", 192, 0.62), ("icon-512.png", 512, 0.62)]:
        square_tile(mark, size, fill).convert("RGB").save(os.path.join(OUT, name), optimize=True)
        print(name)


if __name__ == "__main__":
    main()
