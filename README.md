# Shipping label PDF to ZPL: free barcode checker and API examples

Your shipping label looks sharp on the screen, but the barcode prints blurry or will not scan. This page shows how to find out why before you print, with a small free program that runs on your own computer. It also has examples for turning labels into ZPL, the language many label printers use.

![The same barcode twice. Shrunk with the whole page, its thin bars are 1 or 2 dots wide and it does not read. At a tested size, all are 2 dots wide and it reads.](pictures/same-barcode-two-ways.png)

## Why it happens

A label printer makes only black dots of one fixed size. A common 203 dpi printer has [8 dots per millimetre](https://www.zebra.com/content/dam/zebra_dam/en/tech-specs/zd220-tech-specs-en-us.pdf). It cannot print half a dot or a grey edge.

A barcode's thinnest bar might be 2.64 dots wide in the PDF. Each bar then gets 2 or 3 dots, depending on where it falls, although all of them should be equal. If the page is also shrunk to fit the label, the thin bars drop to 1 or 2 dots and the barcode may not read at all.

So there are two things to check: the size the label is printed at, and whether the thin bars come out even.

## Check a label

You need Python 3.11 or newer.

```bash
git clone https://github.com/ashflux9/shipping-label-pdf-to-zpl-examples.git
cd shipping-label-pdf-to-zpl-examples
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python check_label.py sample/letter-page.pdf --fit 4x6
```

In Windows PowerShell, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` for the third and fourth lines.

The sample is a made-up 4 x 6 label on a Letter page. `--fit 4x6` shrinks the whole page to the label, as "fit to page" does in a print window:

```text
Page 8.50 x 11.00 in, printed at 47.1% on a 203 dpi printer

Code128  ZZ0000000000000001
  reads back:  NO
  thin bars:   1.24 dots wide in theory
  printed as:  6 thin bars of 1 dot, 2 thin bars of 2 dots
  printed as:  19 thin gaps of 1 dot
  UNEVEN: bars and gaps that should all be equally wide are not
  tested sizes that come out even: --scale 75.77
```

For your own label, use `--dpi 300` or `--dpi 600` if your printer has that. `--save dots.png` saves a simulated picture of the printer's dots, so you can zoom in and look.

The program ends with exit code 0 when every check passes, 1 when something needs a look and 2 when the file could not be checked, so a script can stop a bad label.

## Fix it

Try these in order. The first one often makes the others unnecessary.

1. **Get a label-sized file.** If your shipping site offers a 4 x 6 format, choose it instead of Letter or A4. ShipStation, for example, has this under [Document Options](https://help.shipstation.com/hc/articles/360025853212), together with the label's dpi.
2. **Print at actual size.** Turn off "fit to page" and set the paper size to your real label size.
3. **Cut the label out of the page.** Give its left, top, width and height in inches:

   ```bash
   python check_label.py sample/letter-page.pdf --area 0.25,0.25,4,6
   ```

   The barcode now reads back in software, but its gaps are still uneven: 16 of 2 dots and 3 of 3 dots.
4. **Use a size that fits whole dots.** The check tries sizes and lists those that came out even. Add one, and save the result as ZPL:

   ```bash
   python check_label.py sample/letter-page.pdf --area 0.25,0.25,4,6 --scale 75.77 --zpl label.zpl
   ```

   All 8 thin bars and 19 thin gaps are now 2 dots wide.

   **75.77 is only right for this sample.** Use the sizes the check lists for your own label, and keep to your carrier's rules for label size, barcode size and the clear space around it. A barcode that reads in software can still be refused by a carrier.
5. **Send the ZPL without a printer driver**, so nothing resizes it again. For a network printer that takes ZPL on port 9100, that is often `nc -w 3 PRINTER_ADDRESS 9100 < label.zpl`.

Uneven bars do not always stop a barcode from scanning. They leave less room for a worn print head, a fast conveyor or a poor scanner.

## What the check cannot tell you

- It works out the dots in software. Your PDF viewer, driver, print head and label paper can still change the result, and it is not an official barcode grade. I have not tested it with a real label printer. Print one label and scan it before you print many.
- Bar widths are measured for Code 128 (also GS1-128), EAN and UPC. Other kinds, such as QR codes, are only read back.
- Postal bar codes such as the USPS Intelligent Mail barcode are not found. Look at those yourself.
- If the same barcode is on the label twice, it may be listed once.
- One print size cannot suit every barcode when a label has several with different bar widths. Then each may need to be redrawn on its own.

## Doing it for many labels

The free check works well when you know where the label is on the page and can pick the size yourself. For many labels, or labels with several barcodes, I made a paid service: [Shipping Label PDF to ZPL, Barcode Checked](https://rapidapi.com/Ash-eN0oPWMBG/api/shipping-label-pdf-to-zpl-barcode-checked) on RapidAPI. It looks for the labels on a page, redraws each barcode it safely can on whole dots, and reads the finished label back. The answer says for every barcode found whether it matched, changed or could not be read.

| | Free check here | Paid service |
| --- | --- | --- |
| Reads barcodes back after conversion | Yes | Yes |
| Label PDF to ZPL | Yes, one page at a time | Yes, several pages and labels at once |
| Finds the label on the page | No, you give its place | Yes, with a warning when it is unsure |
| Fits barcodes to whole dots | By resizing the whole label | By redrawing each barcode |
| Where your file goes | Stays on your computer | Sent to the service |
| Account | None | RapidAPI account |

| Example | What it shows | Needs |
| --- | --- | --- |
| [convert.sh](examples/convert.sh) | One call: label in, ZPL out, or an error if a barcode did not pass | curl |
| [convert.py](examples/convert.py) | Saves each label and prints the barcode report | Python 3.9+ |
| [convert.mjs](examples/convert.mjs) | Saves only labels whose barcodes matched | Node.js 20+ |

Subscribe to a plan on the page above, copy your key, then:

```bash
cd examples
export RAPIDAPI_KEY=YOUR_KEY
python convert.py ../sample/letter-page.pdf
```

```text
letter-page-1.zpl: 812 x 1218 dots
  matched: Code 128 ZZ0000000000000001
  matched: QR Code HTTPS://EXAMPLE.COM/T/1
  note: The Code 128 barcode was made 14% wider to fit whole printer dots. Its thinnest bar is now 14.8 thousandths of an inch.
```

**Cost:** 50 labels a month are free, though RapidAPI may ask for a payment card, and paid plans start at $15 a month for 3,000. The Pricing tab on the service's page has the current plans. Each label returned counts as one, and a refused file may count as one too. RapidAPI charges its own fee for traffic above 10,240 MB a month.

**Limits:** A file can have 2 pages on the free plan and 5 to 20 on paid ones. The ZPL is a picture of the label, not separate text and barcode commands. Postal bar codes are kept as pictures and not checked. Its checks are also done in software, so test one printed label first. Redrawing can change a barcode's size, so your carrier's size rules matter here too. Send shipping labels only, and nothing with health details, bank or card details, or government ID numbers. We don't keep your files. RapidAPI may keep request logs for up to 7 days.

## Questions

Open an issue if something here does not work. Please use a made-up label, because real ones show names and addresses. The code is under the [MIT license](LICENSE), and [make_sample.py](make_sample.py) draws the sample labels.

Zebra and ZPL are trademarks of their owner. This page is not affiliated with Zebra Technologies.
