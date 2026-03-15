import json
from reportlab.lib.pagesizes import landscape, letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfgen import canvas as pdfcanvas

BG_DARK  = HexColor('#0f172a')
BG_CARD  = HexColor('#1e293b')
ACCENT   = HexColor('#38bdf8')
ACCENT2  = HexColor('#818cf8')
TEXT     = HexColor('#f1f5f9')
MUTED    = HexColor('#94a3b8')


def _add_dark_bg(canvas, doc):
    """Draw a dark background on every page via canvas callback."""
    canvas.saveState()
    canvas.setFillColor(BG_DARK)
    canvas.rect(0, 0, doc.pagesize[0], doc.pagesize[1], fill=1, stroke=0)
    canvas.restoreState()


def generate_pdf(slides_data, output_path="presentation.pdf"):
    """
    Generates a richly-designed PDF presentation from slides_data.
    slides_data: list of {"title", "subtitle", "content", "bullets", "summary"} dicts
    """
    print(f"Generating PDF presentation at {output_path}...")

    PAGE_W, PAGE_H = landscape(letter)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(letter),
        rightMargin=60,
        leftMargin=60,
        topMargin=50,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    slide_num_style = ParagraphStyle('SlideNum', fontSize=10, textColor=MUTED, leading=14, spaceAfter=4)
    title_style = ParagraphStyle('SlideTitle', fontSize=34, leading=42, textColor=ACCENT,
                                 fontName='Helvetica-Bold', spaceAfter=8)
    subtitle_style = ParagraphStyle('SlideSubtitle', fontSize=16, leading=22, textColor=MUTED,
                                    fontName='Helvetica-Oblique', spaceAfter=14)
    body_style = ParagraphStyle('SlideBody', fontSize=13, leading=20, textColor=TEXT,
                                fontName='Helvetica', spaceAfter=5, leftIndent=0)
    bullet_style = ParagraphStyle('SlideBullet', fontSize=12, leading=18, textColor=TEXT,
                                  fontName='Helvetica', spaceAfter=4, leftIndent=18)
    summary_style = ParagraphStyle('SlideSummary', fontSize=11, leading=17, textColor=MUTED,
                                   fontName='Helvetica-Oblique', spaceBefore=10, leftIndent=8)

    total = len(slides_data)
    story = []

    for i, slide in enumerate(slides_data):
        # Slide number
        story.append(Paragraph(f"SLIDE  {i + 1}  /  {total}", slide_num_style))
        story.append(HRFlowable(width='100%', thickness=1, color=ACCENT2, spaceAfter=10))

        # Title
        title = slide.get("title", f"Slide {i+1}")
        story.append(Paragraph(title, title_style))

        # Optional subtitle
        subtitle = slide.get("subtitle", "")
        if subtitle:
            story.append(Paragraph(subtitle, subtitle_style))

        story.append(Spacer(1, 0.12 * inch))

        # Main body content
        content = slide.get("content", "")
        if content:
            for line in content.split('\n'):
                line = line.strip()
                if line:
                    story.append(Paragraph(line, body_style))
                    story.append(Spacer(1, 0.04 * inch))

        # Bullet points
        bullets = slide.get("bullets", [])
        if isinstance(bullets, list) and bullets:
            story.append(Spacer(1, 0.08 * inch))
            for bullet in bullets:
                clean = str(bullet).lstrip('- *').strip()
                if clean:
                    story.append(Paragraph(f"\u2022\u2002{clean}", bullet_style))

        # Key takeaway
        summary = slide.get("summary", "")
        if summary:
            story.append(Spacer(1, 0.10 * inch))
            story.append(HRFlowable(width='40%', thickness=1, color=ACCENT, spaceAfter=5))
            story.append(Paragraph(f"<b>Key Takeaway:</b>  {summary}", summary_style))

        story.append(PageBreak())

    doc.build(story,
              onFirstPage=_add_dark_bg,
              onLaterPages=_add_dark_bg)

    print(f"PDF successfully saved to {output_path}")
    return output_path


if __name__ == "__main__":
    sample_data = [
        {
            "title": "Introduction to the Golden Ratio",
            "subtitle": "A number found throughout nature and art",
            "content": "The golden ratio (φ ≈ 1.618) is one of the most fascinating constants in mathematics. "
                       "It surfaces repeatedly in geometry, biology, architecture, and art.",
            "bullets": [
                "Defined as a/b = (a+b)/a = φ ≈ 1.618",
                "Appears naturally in the Fibonacci sequence ratios",
                "Found in the spiral of nautilus shells and sunflower seeds",
                "Used by ancient Greek architects in the Parthenon proportions",
                "Studied extensively by Leonardo da Vinci and Luca Pacioli",
            ],
            "summary": "The golden ratio is a universal constant that bridges mathematics, nature, and human aesthetics."
        },
    ]
    generate_pdf(sample_data, "test_presentation.pdf")
