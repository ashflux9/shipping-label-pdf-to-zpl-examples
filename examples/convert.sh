#!/bin/sh
# Turn a shipping label into ZPL with one API call.
#   export RAPIDAPI_KEY=YOUR_KEY
#   sh convert.sh ../sample/letter-page.pdf label.zpl
set -eu
HOST=shipping-label-pdf-to-zpl-barcode-checked.p.rapidapi.com

# strict=true gives an error instead of a label when a barcode did not pass the check.
curl --fail-with-body -sS "https://$HOST/v1/convert?dpi=203&output=zpl&strict=true" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" \
  -H "X-RapidAPI-Host: $HOST" \
  -F "file=@$1" \
  -o "$2" || { cat "$2" >&2; rm -f "$2"; exit 1; }
echo "Saved $2"
