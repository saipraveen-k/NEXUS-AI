"""Render selected PDF pages to a contact sheet for visual QA. python tools/thumbs.py file.pdf out.jpg 1,2,5-8 [scale]"""
import sys
import pypdfium2 as pdfium
from PIL import Image
pdf = pdfium.PdfDocument(sys.argv[1])
spec = sys.argv[3]
scale = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
pages = []
for part in spec.split(","):
    if "-" in part:
        a, b = map(int, part.split("-")); pages += list(range(a, b + 1))
    else:
        pages.append(int(part))
imgs = [pdf[p - 1].render(scale=scale).to_pil() for p in pages if p <= len(pdf)]
cols = min(4, len(imgs)); rows = (len(imgs) + cols - 1) // cols
w = max(i.width for i in imgs); h = max(i.height for i in imgs)
sheet = Image.new("RGB", (cols * w + (cols + 1) * 8, rows * h + (rows + 1) * 8), "#888")
for k, im in enumerate(imgs):
    sheet.paste(im, (8 + (k % cols) * (w + 8), 8 + (k // cols) * (h + 8)))
sheet.save(sys.argv[2], quality=80)
print(len(imgs), "pages")
