"""Generate the editable SVG, vector PDF and PNG for the unified CAP-SAEA figure.

Dependencies: reportlab, pymupdf.
Usage: python draw_architecture_v33.py
Outputs are written beside this script. The PDF is 7.2 inches wide.
"""

from pathlib import Path
import math
import xml.etree.ElementTree as ET
from html import escape

import pymupdf
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import toColor as HexColor


ROOT = Path(__file__).resolve().parent
W, H = 1600, 585
SCALE = 7.2 * 72 / W
STEM = "fig_CAP_SAEA_architecture_revised"
COLORS = {
    "ink": "#223247", "muted": "#536478", "line": "#52647A",
    "blue": "#2D639A", "blue_bg": "#F3F7FC",
    "teal": "#24776E", "teal_bg": "#F1F8F6",
    "amber": "#A76226", "amber_bg": "#FDF7EF",
    "purple": "#7654A3", "purple_bg": "#F7F4FB",
    "border": "#C7D1DC", "white": "#FFFFFF",
}

import os
import matplotlib
font_root = Path(os.environ.get("CAP_FONT_DIR", "C:/Windows/Fonts"))
for name, filename in [
    ("TimesNewRoman", "times.ttf"), ("TimesNewRoman-Bold", "timesbd.ttf"),
    ("TimesNewRoman-Italic", "timesi.ttf"), ("TimesNewRoman-BoldItalic", "timesbi.ttf"),
]:
    path = font_root / filename
    if not path.is_file():
        suffix = {"times.ttf":"", "timesbd.ttf":"-Bold", "timesi.ttf":"-Italic", "timesbi.ttf":"-BoldItalic"}[filename]
        path = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / ("DejaVuSerif"+suffix+".ttf")
    pdfmetrics.registerFont(TTFont(name, str(path)))


class Drawing:
    def __init__(self):
        self.pdf = canvas.Canvas(
            str(ROOT / f"{STEM}.pdf"), pagesize=(W*SCALE, H*SCALE),
            initialFontName="TimesNewRoman"
        )
        self.pdf.setTitle("CAP-SAEA: unified optimization architecture")
        self.pdf.setAuthor("CAP-SAEA manuscript")
        self.pdf.scale(SCALE, SCALE)
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">',
            '<title id="title">CAP-SAEA unified architecture</title>',
            '<desc id="desc">Fixed-snapshot initialization, constraint-guided '
            'admission, shared record acquisition, environmental selection, '
            'conditional recovery, predictor replay, budget and generation limits, and final '
            'feasible nondominated endpoint.</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
        ]
        self.text_bounds = []
        self.overflows = []

    def rect(self, x, y, w, h, fill="white", stroke=None, radius=10, lw=1.6):
        c = self.pdf
        c.setFillColor(HexColor(fill))
        c.setStrokeColor(HexColor(stroke or fill))
        c.setLineWidth(lw)
        c.roundRect(x, H-y-h, w, h, radius, stroke=bool(stroke), fill=1)
        self.svg.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke or "none"}" stroke-width="{lw}"/>'
        )

    def line(self, points, color=None, lw=2.4, dashed=False, arrow=False,
             corner_radius=0):
        color = color or COLORS["line"]
        c = self.pdf
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(lw)
        c.setLineJoin(0)
        c.setDash([8, 5] if dashed else [])
        p = c.beginPath()
        p.moveTo(points[0][0], H-points[0][1])
        svg_path = f"M {points[0][0]} {points[0][1]}"
        for i in range(1,len(points)-1):
            a,b,z=points[i-1],points[i],points[i+1]
            before=math.dist(a,b);after=math.dist(b,z)
            radius=min(corner_radius,before/2,after/2)
            if radius:
                entry=tuple(b[j]+(a[j]-b[j])*radius/before for j in (0,1))
                exit=tuple(b[j]+(z[j]-b[j])*radius/after for j in (0,1))
                c1=tuple(entry[j]+(b[j]-entry[j])*2/3 for j in (0,1))
                c2=tuple(exit[j]+(b[j]-exit[j])*2/3 for j in (0,1))
                p.lineTo(entry[0],H-entry[1])
                p.curveTo(c1[0],H-c1[1],c2[0],H-c2[1],exit[0],H-exit[1])
                svg_path+=f" L {entry[0]} {entry[1]} Q {b[0]} {b[1]} {exit[0]} {exit[1]}"
            else:
                p.lineTo(b[0],H-b[1])
                svg_path+=f" L {b[0]} {b[1]}"
        p.lineTo(points[-1][0],H-points[-1][1])
        svg_path+=f" L {points[-1][0]} {points[-1][1]}"
        c.drawPath(p)
        c.setDash([])
        dash = ' stroke-dasharray="8 5"' if dashed else ""
        self.svg.append(
            f'<path d="{svg_path}" fill="none" stroke="{color}" '
            f'stroke-width="{lw}" stroke-linejoin="miter"{dash}/>'
        )
        if arrow:
            x, y = points[-1]
            px, py = points[-2]
            angle = math.atan2(y-py, x-px)
            length, half = 8, 3.2
            left = (x-length*math.cos(angle)+half*math.sin(angle),
                    y-length*math.sin(angle)-half*math.cos(angle))
            right = (x-length*math.cos(angle)-half*math.sin(angle),
                     y-length*math.sin(angle)+half*math.cos(angle))
            self.polygon([(x, y), left, right], color, color,.6)

    def polygon(self, points, fill, stroke, lw=1.7):
        c = self.pdf
        c.setStrokeColor(HexColor(stroke))
        c.setFillColor(HexColor(fill))
        c.setLineWidth(lw)
        p = c.beginPath()
        p.moveTo(points[0][0], H-points[0][1])
        for x, y in points[1:]:
            p.lineTo(x, H-y)
        p.close()
        c.drawPath(p, stroke=1, fill=1)
        self.svg.append(
            f'<polygon points="{" ".join(f"{x},{y}" for x,y in points)}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>'
        )

    def text(self, x, y, content, size=24, color=None, bold=False,
             align="left", limit=None):
        """Draw mixed regular/math-style spans; y is the base line."""
        color = "#111111"
        if not (font_root / "times.ttf").exists():
            size *= .79
        runs = []
        def walk(node, fs, shift, weight, italic):
            if node.text:
                runs.append((node.text, fs, shift, weight, italic))
            for child in node:
                cf, cs = fs, shift
                cw, ci = weight, italic
                if child.tag == "b":
                    cw = True
                elif child.tag == "i":
                    ci = True
                elif child.tag == "sub":
                    cf, cs = fs*.73, shift+fs*.24
                elif child.tag == "sup":
                    cf, cs = fs*.73, shift-fs*.36
                walk(child, cf, cs, cw, ci)
                if child.tail:
                    runs.append((child.tail, fs, shift, weight, italic))
        walk(ET.fromstring(f"<r>{content}</r>"), size, 0, bold, False)
        def fname(weight, italic):
            return "TimesNewRoman" + ("-BoldItalic" if weight and italic else
                              "-Bold" if weight else "-Italic" if italic else "")
        widths = [pdfmetrics.stringWidth(t, fname(b, i), fs)
                  for t, fs, sh, b, i in runs]
        total = sum(widths)
        if limit is not None and total > limit + .1:
            self.overflows.append(f"Text overflow ({total:.1f}>{limit}): {content}")
        start = x - (total/2 if align == "center" else total if align == "right" else 0)
        self.text_bounds.append((start, y-size, start+total, y+size*.3, content))
        if start < 0 or start+total > W:
            raise ValueError(f"Text outside canvas: {content}")
        c = self.pdf
        c.setFillColor(HexColor(color))
        self.svg.append(f'<text fill="{color}" font-family="Times New Roman, Times, serif">')
        cursor = start
        for (t, fs, shift, b, i), width in zip(runs, widths):
            c.setFont(fname(b, i), fs)
            c.drawString(cursor, H-y-shift, t)
            style = (' font-weight="700"' if b else "") + (
                ' font-style="italic"' if i else "")
            self.svg.append(
                f'<tspan x="{cursor:.3f}" y="{y+shift:.3f}" '
                f'font-size="{fs:.3f}"{style}>{escape(t)}</tspan>'
            )
            cursor += width
        self.svg.append("</text>")

    def panel(self, x, y, w, h, title, subtitle, color, bg):
        self.rect(x, y, w, h, bg, color, 12, 1.8)
        self.rect(x, y, w, 59, color, None, 12)
        self.rect(x, y+35, w, 24, color, None, 0)
        self.text(x+22, y+37, title, 28, "white", True, limit=w-44)
        self.text(x+22, y+89, subtitle, 23, COLORS["muted"], limit=w-44)

    def badge(self, x, y, label="R"):
        self.rect(x, y, 31, 29, COLORS["teal"], radius=5)
        self.text(x+15.5, y+22, label, 22, "white", True, "center")

    def save(self):
        if self.overflows:
            raise ValueError("\n".join(self.overflows))
        self.svg.append("</svg>")
        (ROOT / f"{STEM}.svg").write_text("\n".join(self.svg), encoding="utf-8")
        self.pdf.showPage()
        self.pdf.save()
        with pymupdf.open(ROOT / f"{STEM}.pdf") as doc:
            page = doc[0]
            page.get_pixmap(matrix=pymupdf.Matrix(3.3, 3.3)).save(
                ROOT / f"{STEM}.png")
            if page.get_images():
                raise AssertionError("Expected vector-only PDF.")
            if len(page.get_text().strip()) < 200:
                raise AssertionError("PDF text unexpectedly missing.")
        ET.parse(ROOT / f"{STEM}.svg")
        print(f"Saved PDF, editable SVG and PNG; {len(self.text_bounds)} text lines.")
        print(f"PDF size: {W*SCALE:.1f} x {H*SCALE:.1f} pt; "
              f"23 px text = {23*SCALE:.2f} pt at intended print width.")
