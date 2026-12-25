"""Makes the CV and the resume as PDF from what is saved in the panel. Same design as the original Word file."""
import io
import re
from html import escape
from pathlib import Path

from django.core.cache import cache
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).parent
for face in ("Regular", "Bold", "Italic"):
    pdfmetrics.registerFont(TTFont(f"Arimo-{face}", str(HERE / f"Arimo-{face}.ttf")))
pdfmetrics.registerFontFamily("Arimo-Regular", normal="Arimo-Regular", bold="Arimo-Bold", italic="Arimo-Italic", boldItalic="Arimo-Bold")

BLUE, GREY, TEXT, RULE = "#0b57d0", "#757575", "#1f1f1f", "#9e9e9e"
MARGIN, WIDTH = 43, A4[0] - 86
LIMIT = {"cv": 3, "resume": 1}
SECTIONS = {
    "cv": [("experience", "EXPERIENCE"), ("education", "EDUCATION"), ("certificate", "CERTIFICATES"), ("skill", "SKILLS"), ("language", "LANGUAGES"), ("project", "PROJECTS"), ("award", "HONOURS AND AWARDS"), ("volunteer", "VOLUNTEERING AND LEADERSHIP")],
    "resume": [("experience", "EXPERIENCE"), ("education", "EDUCATION"), ("certificate", "CERTIFICATES"), ("skill", "SKILLS"), ("language", "LANGUAGES"), ("project", "PROJECTS"), ("award", "HONOURS AND AWARDS"), ("volunteer", "VOLUNTEERING")],
}


class Heading(Flowable):
    def __init__(self, text, size):
        super().__init__()
        self.text, self.size, self.width, self.height = text, size, WIDTH, size * 2.35

    def draw(self):
        c, t = self.canv, self.canv.beginText(0, self.size * 0.75)
        t.setFont("Arimo-Regular", self.size)
        t.setCharSpace(1.3)
        t.setFillColor(HexColor(TEXT))
        t.textOut(self.text)
        c.drawText(t)
        c.setStrokeColor(HexColor(RULE))
        c.setLineWidth(0.6)
        c.line(0, 0, self.width, 0)


class Photo(Flowable):
    def __init__(self, source, size):
        super().__init__()
        self.source, self.width, self.height = source, size, size

    def draw(self):
        c = self.canv
        c.saveState()
        p = c.beginPath()
        p.roundRect(0, 0, self.width, self.height, self.width * 0.16)
        c.clipPath(p, stroke=0)
        w, h = self.source.getSize()
        k = self.width / min(w, h)  # fill the square, keep the face at the top
        c.drawImage(self.source, (self.width - w * k) / 2, self.height - h * k, w * k, h * k)
        c.restoreState()


def rich(text):
    return re.sub(r"\*(.+?)\*", r"<b>\1</b>", escape(text.strip()))


def lines(text):
    return [t.strip(" •\t") for t in text.splitlines() if t.strip(" •\t")]


def link(address):
    a = address.strip()
    url = a if re.match(r"(https?://|mailto:|tel:)", a) else f"https://{a}"
    return f'<link href="{escape(url, quote=True)}" color="{BLUE}">{escape(re.sub(r"^https?://", "", a).rstrip("/"))}</link>'


def story(kind, profile, items, details, k):
    s = lambda name, size, color=TEXT, font="Arimo-Regular", lead=1.24, **x: ParagraphStyle(name, fontName=font, fontSize=size * k, leading=size * k * lead, textColor=HexColor(color), **x)
    body, small = s("body", 8.6), s("small", 8.6, GREY)
    title, tech = s("title", 8.8, BLUE, "Arimo-Bold"), s("tech", 8.4, GREY, "Arimo-Italic")
    point = s("point", 8.5, leftIndent=11 * k, bulletIndent=4 * k)
    plain = TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    resume = kind == "resume"

    contact = [Paragraph(escape(profile.phone), body), Paragraph(f'<link href="mailto:{escape(profile.email)}">{escape(profile.email)}</link>', body)]
    named = [f'<link href="{escape(x.url, quote=True)}" color="{BLUE}">{escape(x.name)}</link>' for x in profile.cv_links]
    contact += [Paragraph("  |  ".join(named), body)] if named else []
    contact += [Paragraph(link(profile.website), body)] if profile.website else []
    contact.append(Paragraph(escape(profile.address), body))
    contact += [Paragraph(f"{escape(d.label)}: {link(d.link) if d.link and not d.value else escape(d.value)}", body) for d in details]
    name = [Paragraph(escape(profile.name), s("name", 20, "#1a1a1a", "Arimo-Bold")), Spacer(1, 3 * k), Paragraph(escape(profile.role), s("role", 11.2, BLUE))]
    photo = Photo(ImageReader(profile.photo.path if profile.photo else str(HERE / "photo.jpg")), 60 * k)
    out = [Table([[photo, name, contact]], colWidths=[70 * k, WIDTH * 0.56 - 70 * k, WIDTH * 0.44], style=plain), Spacer(1, 6 * k)]
    out += [Heading("SUMMARY", 9.4 * k), Spacer(1, 5 * k), Paragraph(rich(profile.resume_summary if resume else profile.cv_summary), body), Spacer(1, 4 * k)]

    for key, label in SECTIONS[kind]:
        rows = [i for i in items if i.section == key]
        if not rows:
            continue
        blocks = []
        if key == "skill" and resume:
            flat = [t for i in rows for t in lines(i.resume_points or i.points)]
            pairs = [flat[n:n + 2] + [""] * (2 - len(flat[n:n + 2])) for n in range(0, len(flat), 2)]
            blocks.append([Table([[Paragraph(rich(x), body) if x else "" for x in p] for p in pairs], colWidths=[WIDTH / 2] * 2, style=TableStyle([*plain.getCommands(), ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * k)]))])
        elif key == "skill":
            for i in rows:
                flat = lines(i.points)
                half = (len(flat) + 1) // 2
                grid = [[Paragraph(rich(flat[n]), body), Paragraph(rich(flat[n + half]), body) if n + half < len(flat) else ""] for n in range(half)]
                blocks.append([Paragraph(escape(i.title), s("group", 8.7, font="Arimo-Bold")), Spacer(1, 2 * k), Table(grid or [["", ""]], colWidths=[WIDTH / 2] * 2, style=TableStyle([*plain.getCommands(), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6 * k)])), Spacer(1, 3 * k)])
        elif key == "language":
            blocks.append([Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;".join(f'{escape(i.title)} <font color="{GREY}">{escape(i.place)}</font>' for i in rows), body)])
        else:
            for i in rows:
                if resume and key == "certificate":
                    cell = [Paragraph(escape(i.resume_title or f"{i.title}, {i.place}"), title)]
                else:
                    cell = [Paragraph(escape((resume and i.resume_title) or i.title), title)]
                    cell += [Paragraph(escape(i.place), small)] if i.place else []
                    cell += [Paragraph(escape(i.tech), tech)] if i.tech else []
                    texts = lines((resume and i.resume_points) or i.points)
                    cell += [Paragraph(rich(t), point, bulletText="•") if len(texts) > 1 or key in ("experience", "project") else Paragraph(rich(t), body) for t in texts]
                    cell += [Paragraph("  |  ".join(link(x) for x in lines(i.links)), body)] if i.links.strip() else []
                blocks.append([Table([[Paragraph(escape(i.when), small), cell]], colWidths=[88 * k, WIDTH - 88 * k], style=plain), Spacer(1, (3 if resume else 4.5) * k)])
        head = [Spacer(1, 4 * k), Heading(label, 9.4 * k), Spacer(1, 5 * k)]
        out += [KeepTogether([*head, *blocks[0]]), *(KeepTogether(b) for b in blocks[1:])]
    if profile.interests and not resume:
        out += [Spacer(1, 4 * k), Heading("INTERESTS", 9.4 * k), Spacer(1, 5 * k), Paragraph(rich(profile.interests), body)]
    return out


def make(kind):
    """Returns (pdf bytes, pages). The text gets a little smaller, down to 84%, when that keeps the page limit."""
    from portfolio.models import CVItem, Profile

    kept = cache.get(f"pdf:{kind}")
    if kept:
        return kept
    profile = Profile.objects.first()
    resume = kind == "resume"
    items = list(CVItem.objects.filter(**{"in_resume" if resume else "in_cv": True}))
    details = list(profile.details.filter(**{"on_resume" if resume else "on_cv": True}))
    for k in (1.04, 1, 0.96, 0.92, 0.88, 0.84):
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=MARGIN - 6, rightMargin=MARGIN - 6, topMargin=30, bottomMargin=30, title=f"{profile.name}, {'resume' if resume else 'CV'}", author=profile.name, subject=profile.role)
        doc.build(story(kind, profile, items, details, k))
        if doc.page <= LIMIT[kind]:
            break
    kept = out.getvalue(), doc.page
    cache.set(f"pdf:{kind}", kept, 86400)
    return kept
