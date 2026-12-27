"""Draw the made-up label used in these examples. Needs: pip install reportlab"""
from reportlab.graphics.barcode import code128, qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


def label(path, thin_bar_inches, page=(4, 6), left=0, top=0):
    c = canvas.Canvas(path, pagesize=(page[0] * inch, page[1] * inch), invariant=1)
    c.setTitle("Made-up sample label")
    c.translate(left * inch, (page[1] - 6 - top) * inch)
    c.setLineWidth(1.5)
    c.rect(0.12 * inch, 0.12 * inch, 3.76 * inch, 5.76 * inch)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(0.3 * inch, 5.4 * inch, "SAMPLE LABEL")
    c.setFont("Helvetica", 11)
    for i, text in enumerate(["From: Example Shop, 1 Sample Road", "To: A. Nobody", "22 Placeholder Street", "Nowhere 00000"]):
        c.drawString(0.3 * inch, (5.0 - 0.22 * i) * inch, text)
    c.line(0.12 * inch, 4.1 * inch, 3.88 * inch, 4.1 * inch)
    bars = code128.Code128("ZZ0000000000000001", barWidth=thin_bar_inches * inch, barHeight=1.2 * inch, quiet=0)
    bars.drawOn(c, (4 * inch - bars.width) / 2, 2.6 * inch)
    c.setFont("Helvetica", 12)
    c.drawCentredString(2 * inch, 2.35 * inch, "ZZ 0000 0000 0000 0001")
    c.line(0.12 * inch, 2.1 * inch, 3.88 * inch, 2.1 * inch)
    q = qr.QrCodeWidget("HTTPS://EXAMPLE.COM/T/1", barLevel="M")
    x0, y0, x1, y1 = q.getBounds()
    side = 1.3 * inch
    d = Drawing(side, side, transform=[side / (x1 - x0), 0, 0, side / (y1 - y0), 0, 0])
    d.add(q)
    d.drawOn(c, 0.3 * inch, 0.5 * inch)
    c.setFont("Helvetica", 10)
    c.drawString(1.8 * inch, 1.1 * inch, "Made-up data for testing")
    c.save()


if __name__ == "__main__":
    # 0.013 inch is 2.64 dots at 203 dpi, so the bars cannot all be the same width.
    label("sample/label.pdf", 0.013)
    # The same label on a Letter page, as many shipping sites hand it out.
    label("sample/letter-page.pdf", 0.013, page=(8.5, 11), left=0.25, top=0.25)
