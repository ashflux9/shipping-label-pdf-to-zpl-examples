"""Check whether the barcodes on a label will survive a label printer.

    python check_label.py label.pdf
    python check_label.py label.pdf --fit 4x6
    python check_label.py page.pdf --area 0.25,0.25,4,6 --zpl label.zpl

It draws the page in pure black and white at your printer's resolution, the
way a printer driver has to, then looks at the result in two ways:

1. Does every barcode still read, with the same data as in the original file?
2. Are its thin bars, and its thin gaps, all the same number of printer dots wide?

Exit code: 0 every check passed, 1 something needs a look, 2 the file could not be checked.
Runs on your computer. Nothing is uploaded.
"""
import argparse
import math
import sys
from collections import Counter

import pypdfium2 as pdfium
import zxingcpp
from PIL import Image

Image.MAX_IMAGE_PIXELS = 250_000_000  # our own fine drawings are larger than Pillow's usual limit
FINE = 1200  # dpi used to read and measure the original page
# How many bars and spaces, and how many bar units, these barcodes always have.
FIXED = {"EAN13": (59, 95), "UPCA": (59, 95), "EAN8": (43, 67), "UPCE": (33, 51)}


def kind(code):
    return str(code.format).split(".")[-1].replace("-", "").replace(" ", "")


def open_page(path, number, area=None):
    """Return a function that draws the page at any dpi, and the page size in inches.
    `area` keeps one part of it: left, top, width and height in inches."""
    with open(path, "rb") as f:
        is_pdf = b"%PDF-" in f.read(1024)
    if is_pdf:
        pdf = pdfium.PdfDocument(path)
        if not 1 <= number <= len(pdf):
            raise ValueError(f"The file has {len(pdf)} page(s).")
        page = pdf[number - 1]
        whole = tuple(v / 72 for v in page.get_size())
        left, top, width, height = area or (0, 0, *whole)
        # How much to leave out on the left, bottom, right and top, in points.
        cut = tuple(max(0, v) * 72 for v in (left, whole[1] - top - height, whole[0] - left - width, top))

        def draw(dpi):
            return page.render(scale=dpi / 72, crop=cut, grayscale=True).to_pil().convert("L")
    else:
        picture = Image.open(path)
        own = float(picture.info.get("dpi", (0, 0))[0])
        if own < 50:
            raise ValueError("This picture does not say how big it is in inches. Use the original PDF.")
        whole = picture.width / own, picture.height / own
        left, top, width, height = area or (0, 0, *whole)
        grey = picture.convert("L").crop([round(v * own) for v in (left, top, left + width, top + height)])

        def draw(dpi):
            size = max(1, round(width * dpi)), max(1, round(height * dpi))
            return grey.resize(size, Image.Resampling.BILINEAR)
    if min(left, top) < 0 or min(width, height) <= 0 or left + width > whole[0] + 0.01 or top + height > whole[1] + 0.01:
        raise ValueError(f"That area is not inside the {whole[0]:.2f} x {whole[1]:.2f} in page.")
    if width * height > 200:
        raise ValueError("The page is too large for this small checker.")
    return draw, (width, height)


def as_printed(draw, size, dpi):
    """The page as printer dots. A thermal printer has no grey, so a dot is black when ink covers over half of it."""
    finer = min(12, max(3, int(math.sqrt(200e6 / (size[0] * size[1])) / dpi)))  # up to about 200 million points
    return draw(dpi * finer).reduce(finer).point(lambda v: 0 if v < 128 else 255)


def read(picture):
    return [c for c in zxingcpp.read_barcodes(picture) if c.valid]


def runs(line):
    """Lengths of the black and white stretches in a row of dots, from first bar to last."""
    dark = [v < 128 for v in line]
    if True not in dark:
        return []
    dark = dark[dark.index(True):len(dark) - dark[::-1].index(True)]
    out, last = [], None
    for d in dark:
        if d == last:
            out[-1] += 1
        else:
            out.append(1)
            last = d
    return out


def scan_line(picture, code, along, shrink=1.0):
    """One row of dots across a striped barcode. `along` is how far down the bars to look, 0 to 1.
    `shrink` is the size of this picture compared with the one the barcode was found in."""
    p = code.position
    corners = [p.top_left, p.top_right, p.bottom_right, p.bottom_left]
    xs, ys = [c.x * shrink for c in corners], [c.y * shrink for c in corners]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    sideways = abs(p.top_right.y - p.top_left.y) > abs(p.top_right.x - p.top_left.x)
    if sideways:
        left, right, top, bottom = top, bottom, left, right
    pad = max(4, (right - left) / 100)
    at = round(top + (bottom - top) * along)
    first, end = round(left - pad), round(right + pad)
    if sideways:
        box = (at, max(0, first), at + 1, min(picture.height, end))
    else:
        box = (max(0, first), at, min(picture.width, end), at + 1)
    return list(picture.crop(box).tobytes())


def pattern(picture, code):
    """The bars of the original barcode in units of its thinnest bar, and that bar's width in inches."""
    for along in (0.5, 0.4, 0.6, 0.3, 0.7):
        widths = runs(scan_line(picture, code, along))
        name = kind(code)
        if name in FIXED:
            count, units = FIXED[name]
            if len(widths) != count:
                continue
        elif name == "Code128":
            # Every symbol is 3 bars and 3 spaces, 11 units wide. The stop symbol has one more bar.
            if len(widths) < 19 or (len(widths) - 1) % 6:
                continue
            units = (len(widths) - 1) // 6 * 11 + 2
        else:
            return None  # other kinds are only checked by reading them
        one = sum(widths) / units
        shape = [round(w / one) for w in widths]
        if sum(shape) == units and min(shape) == 1 and max(shape) <= 4:
            return shape, one / FINE
    return None


def printed_thin_bars(picture, code, shape, shrink):
    """How many dots wide the one-unit bars, and the one-unit spaces, come out in the printed picture."""
    for along in (0.5, 0.4, 0.6, 0.3, 0.7):
        widths = runs(scan_line(picture, code, along, shrink))
        if len(widths) == len(shape):
            thin = [(i % 2, w) for i, (w, s) in enumerate(zip(widths, shape)) if s == 1]
            return Counter(w for space, w in thin if not space), Counter(w for space, w in thin if space)
    return None


def is_even(seen):
    """True when every thin bar and every thin gap has the same width."""
    return bool(seen) and len(set(seen[0]) | set(seen[1])) == 1


def good_size(draw, size, dpi, code, shape, percent):
    """Find a print size close to `percent` at which this barcode really comes out even."""
    for change in (0, 0.03, -0.03, 0.06, -0.06, 0.1, -0.1):
        p = round(percent + change, 2)
        printed = as_printed(draw, size, dpi * p / 100)
        seen = printed_thin_bars(printed, code, shape, dpi * p / 100 / FINE)
        if is_even(seen) and any(c.text == code.text for c in read(printed)):
            return p
    return None


def write_zpl(picture, path):
    """Save the page as one ZPL picture (^GFA), ready to send to the printer unscaled."""
    row = (picture.width + 7) // 8
    ink = picture.point(lambda v: 255 - v).convert("1", dither=Image.Dither.NONE).tobytes()
    text = (f"^XA\n^PW{picture.width}\n^LL{picture.height}\n^FO0,0\n"
            f"^GFA,{len(ink)},{len(ink)},{row},{ink.hex().upper()}^FS\n^XZ\n")
    with open(path, "w") as f:
        f.write(text)


def numbers(text, between, count, message):
    try:
        found = [float(v) for v in text.split(between)]
    except ValueError:
        found = []
    if len(found) != count:
        raise ValueError(message)
    return found


def main():
    a = argparse.ArgumentParser(description="Check a label's barcodes at your printer's resolution.")
    a.add_argument("file", help="PDF, or a picture that stores its dpi")
    a.add_argument("--dpi", type=int, default=203, help="printer dots per inch (default 203)")
    a.add_argument("--page", type=int, default=1)
    a.add_argument("--area", metavar="L,T,W,H", help="use only this part of the page: left, top, width, height in inches")
    size = a.add_mutually_exclusive_group()
    size.add_argument("--fit", metavar="WxH", help="shrink or enlarge the page to a label size in inches, as 'fit to page' does")
    size.add_argument("--scale", type=float, default=100, help="print size in percent (default 100)")
    a.add_argument("--save", metavar="PNG", help="save a simulated picture of the printer's dots")
    a.add_argument("--zpl", metavar="FILE", help="save that picture as ZPL")
    o = a.parse_args()

    try:
        area = numbers(o.area, ",", 4, "--area needs four numbers, such as 0.25,0.25,4,6") if o.area else None
        draw, (width, height) = open_page(o.file, o.page, area)
        percent = o.scale
        if o.fit:
            w, h = numbers(o.fit.lower(), "x", 2, "--fit needs a size such as 4x6")
            percent = 100 * min(w / width, h / height)
        if not 5 <= percent <= 1000 or not 50 <= o.dpi <= 1200:
            raise ValueError("That size or dpi is out of range.")
        original = draw(FINE)
        printed = as_printed(draw, (width, height), o.dpi * percent / 100)
    except (OSError, ValueError, pdfium.PdfiumError) as e:
        print(f"Could not check this file: {e}", file=sys.stderr)
        return 2

    print(f"Page {width:.2f} x {height:.2f} in, printed at {percent:.1f}% on a {o.dpi} dpi printer")
    if o.save:
        printed.save(o.save, dpi=(o.dpi, o.dpi))
    if o.zpl:
        write_zpl(printed, o.zpl)

    codes = read(original)
    if not codes:
        print("No readable barcode found in the original file. Check it by eye.")
        return 1
    after = Counter((kind(c), c.text) for c in read(printed))
    problem = False
    for code in codes:
        key = (kind(code), code.text)
        same = after[key] > 0
        after[key] -= same
        print(f"\n{key[0]}  {code.text}")
        print("  reads back:  " + ("yes, same data" if same else "NO"))
        problem |= not same
        found = pattern(original, code)
        if not found:
            print("  thin bars:   not measured for this kind of barcode")
            continue
        shape, inches = found
        dots = inches * o.dpi * percent / 100
        print(f"  thin bars:   {dots:.2f} dots wide in theory")
        seen = printed_thin_bars(printed, code, shape, o.dpi * percent / 100 / FINE)
        if not seen:
            print("  printed as:  some bars merged or vanished")
            problem = True
        else:
            for name, widths in zip(("bars", "gaps"), seen):
                print("  printed as:  " + ", ".join(f"{n} thin {name} of {w} dot{'s' * (w != 1)}" for w, n in sorted(widths.items())))
            if is_even(seen):
                continue
            print("  UNEVEN: bars and gaps that should all be equally wide are not")
            problem = True
        better = [good_size(draw, (width, height), o.dpi, code, shape, 100 * n / (inches * o.dpi))
                  for n in (int(dots), int(dots) + 1) if n >= 2]
        better = [f"--scale {b:.2f}" for b in better if b]
        print("  tested sizes that come out even: " + (" or ".join(better) or "none found"))
    print("\nResult: " + ("look at the lines above before printing" if problem else "every check passed"))
    return int(problem)


if __name__ == "__main__":
    sys.exit(main())
