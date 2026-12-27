"""Turn shipping labels into ZPL and show what the barcode check found.

    export RAPIDAPI_KEY=YOUR_KEY
    python convert.py ../sample/letter-page.pdf --dpi 203

Python 3.9 or newer. Nothing to install.
Exit code: 0 every barcode matched, 1 look at the warnings, 2 no answer.
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOST = "shipping-label-pdf-to-zpl-barcode-checked.p.rapidapi.com"


def convert(path, **settings):
    request = urllib.request.Request(
        f"https://{HOST}/v1/convert?{urllib.parse.urlencode(settings)}",
        data=json.dumps({"file_base64": base64.b64encode(path.read_bytes()).decode()}).encode(),
        headers={
            "Content-Type": "application/json",
            "X-RapidAPI-Key": os.environ["RAPIDAPI_KEY"],
            "X-RapidAPI-Host": HOST,
        },
    )
    with urllib.request.urlopen(request, timeout=180) as answer:
        return json.load(answer)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("file", type=Path)
    a.add_argument("--dpi", type=int, default=203, choices=[152, 203, 300, 600])
    o = a.parse_args()
    if "RAPIDAPI_KEY" not in os.environ:
        sys.exit("Set RAPIDAPI_KEY first.")
    try:
        result = convert(o.file, dpi=o.dpi, preview="false")
    except urllib.error.HTTPError as e:
        print(f"Error {e.code}: {e.read().decode(errors='replace')}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"No answer: {e}", file=sys.stderr)
        return 2

    good = True
    for number, label in enumerate(result["labels"], 1):
        out = Path(f"{o.file.stem}-{number}.zpl")
        out.write_text(label["zpl"])
        print(f"{out}: {label['width_dots']} x {label['height_dots']} dots")
        for code in label["barcodes"]:
            print(f"  {code['status']}: {code['type']} {code['data']}")
        for warning in label["warnings"]:
            print(f"  note: {warning}")
        good = good and label["all_barcodes_matched"] and bool(label["barcodes"])
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
