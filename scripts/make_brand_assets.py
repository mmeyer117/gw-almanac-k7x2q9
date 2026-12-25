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


STANDALONE = {0x01} | set(range(0xD0, 0xD8))   # TEM, RST0-7: markers with no length


def _clean_jpeg_bytes(data):
    """The JPEG with every metadata segment removed and the picture data
    untouched: EXIF/XMP (APP1), ICC (APP2), content credentials / C2PA
    (APP11), IPTC (APP13), comments, and whatever follows end-of-image.
    Keeps the JFIF header (APP0), the Adobe color marker (APP14) and the
    codec tables.

    The whole file is walked segment by segment, through every scan, so a
    metadata block tucked between two scans of a progressive JPEG, or junk
    appended after the picture (even junk that itself contains an
    end-of-image marker), goes too. Raises ValueError on a file that does
    not parse: better no logo than an unchecked one."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    out = bytearray(b"\xff\xd8")
    i, n = 2, len(data)
    while True:
        if i + 2 > n or data[i] != 0xFF:
            raise ValueError("truncated or damaged JPEG")
        while i + 2 < n and data[i + 1] == 0xFF:   # fill bytes before a marker
            i += 1
        marker = data[i + 1]
        if marker == 0xD9:                         # end of image: stop here
            out += b"\xff\xd9"
            return bytes(out)
        if marker in STANDALONE:
            out += data[i:i + 2]
            i += 2
            continue
        if i + 4 > n:
            raise ValueError("truncated JPEG")
        length = int.from_bytes(data[i + 2:i + 4], "big")
        seg_end = i + 2 + length
        if length < 2 or seg_end > n:
            raise ValueError("damaged JPEG segment")
        is_app = 0xE0 <= marker <= 0xEF
        if (not is_app and marker != 0xFE) or marker in (0xE0, 0xEE):
            out += data[i:seg_end]
        i = seg_end
        if marker == 0xDA:
            # Start of scan: compressed picture data runs to the next real
            # marker (0xFF00 is an escaped data byte, RSTn belongs to the scan).
            j = i
            while True:
                j = data.find(b"\xff", j)
                if j < 0 or j + 1 >= n:
                    raise ValueError("JPEG has no end-of-image marker")
                nxt = data[j + 1]
                if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                    j += 2
                elif nxt == 0xFF:
                    j += 1
                else:
                    break
            out += data[i:j]
            i = j


def strip_jpeg_metadata(path):
    """Clean a JPEG in place (see _clean_jpeg_bytes). Returns the number of
    bytes removed."""
    with open(path, "rb") as f:
        data = f.read()
    clean = _clean_jpeg_bytes(data)
    # Belt and braces: cleaning what was just cleaned must change nothing.
    if _clean_jpeg_bytes(clean) != clean:
        raise ValueError(f"{path}: metadata survived cleaning")
    removed = len(data) - len(clean)
    if removed:
        with open(path, "wb") as f:
            f.write(clean)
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
    # Only JPEGs can be cleaned here, so anything else in the folder stops
    # the script instead of slipping through unchecked.
    names = sorted(n for n in os.listdir(SRC) if not n.startswith("."))
    other = [n for n in names if not n.lower().endswith((".jpg", ".jpeg"))]
    if other:
        raise SystemExit(
            "assets/brand/ holds files this script cannot strip of metadata: "
            + ", ".join(other) + ". Convert them to JPEG (or remove them) first.")
    for name in names:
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
