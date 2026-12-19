"""Render the manuscript Markdown as an IEEE-style two-column PDF."""

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


DOCS = Path(__file__).resolve().parent
SOURCE = DOCS / "careai_federated_learning_manuscript.md"
OUTPUT = DOCS / "careai_federated_learning_manuscript.pdf"
BLUE = colors.HexColor("#12679b")
PLOT_ACCURACY = colors.HexColor("#2878b5")
PLOT_F1 = colors.HexColor("#e58b36")


def register_fonts() -> None:
    windows_fonts = Path(r"C:\Windows\Fonts")
    font_files = {
        "TNR": windows_fonts / "times.ttf",
        "TNR-Bold": windows_fonts / "timesbd.ttf",
        "TNR-Italic": windows_fonts / "timesi.ttf",
        "TNR-BoldItalic": windows_fonts / "timesbi.ttf",
    }
    if not all(path.exists() for path in font_files.values()):
        raise FileNotFoundError(
            "Times New Roman fonts are required to render the manuscript PDF."
        )
    for name, path in font_files.items():
        pdfmetrics.registerFont(TTFont(name, str(path)))
    pdfmetrics.registerFontFamily(
        "TNR",
        normal="TNR",
        bold="TNR-Bold",
        italic="TNR-Italic",
        boldItalic="TNR-BoldItalic",
    )


STYLES = {
    "title": ParagraphStyle(
        "Title",
        fontName="TNR-Bold",
        fontSize=19,
        leading=21.5,
        alignment=TA_CENTER,
        textColor=BLUE,
        spaceAfter=6,
    ),
    "authors": ParagraphStyle(
        "Authors", fontName="TNR", fontSize=9.3, leading=11.5,
        alignment=TA_CENTER, spaceAfter=5,
    ),
    "abstract": ParagraphStyle(
        "Abstract", fontName="TNR", fontSize=9.4, leading=11.8,
        alignment=TA_JUSTIFY, spaceAfter=4.5,
    ),
    "body": ParagraphStyle(
        "Body", fontName="TNR", fontSize=9.6, leading=11.5,
        alignment=TA_JUSTIFY, spaceAfter=3.2, splitLongWords=1,
    ),
    "h1": ParagraphStyle(
        "H1", fontName="TNR-Bold", fontSize=11.5, leading=13.4,
        textColor=BLUE, alignment=TA_CENTER, spaceBefore=7,
        spaceAfter=5, keepWithNext=True,
    ),
    "h2": ParagraphStyle(
        "H2", fontName="TNR-BoldItalic", fontSize=10.2, leading=12,
        textColor=BLUE, spaceBefore=6, spaceAfter=3, keepWithNext=True,
    ),
    "caption": ParagraphStyle(
        "Caption", fontName="TNR", fontSize=8.3, leading=9.8,
        alignment=TA_LEFT, spaceBefore=2, spaceAfter=4,
    ),
    "table": ParagraphStyle(
        "Table", fontName="TNR", fontSize=7.4, leading=8.7,
        alignment=TA_LEFT,
    ),
    "keywords": ParagraphStyle(
        "Keywords", fontName="TNR", fontSize=9.2, leading=11.2,
        alignment=TA_JUSTIFY, spaceBefore=4,
    ),
    "refs": ParagraphStyle(
        "References", fontName="TNR", fontSize=8.7, leading=10.5,
        alignment=TA_LEFT, spaceAfter=4,
    ),
    "equation": ParagraphStyle(
        "Equation", fontName="TNR-Italic", fontSize=9.5, leading=12,
        alignment=TA_CENTER, spaceBefore=3, spaceAfter=5,
    ),
}


def markup(value: str) -> str:
    value = html.escape(value, quote=False)
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"\*(.+?)\*", r"<i>\1</i>", value)
    value = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', value)
    return (
        value.replace("μ", "mu")
        .replace("±", "+/-")
        .replace("–", "-")
        .replace("—", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("×", "x")
    )


class ManuscriptDocument(BaseDocTemplate):
    def __init__(self, filename: Path) -> None:
        super().__init__(
            str(filename),
            pagesize=letter,
            leftMargin=0.55 * inch,
            rightMargin=0.55 * inch,
            topMargin=0.50 * inch,
            bottomMargin=0.50 * inch,
            title="A Prototype Oncology Workflow with Federated-Learning Demonstrations",
            author="CareAI manuscript authors",
        )
        page_width, page_height = letter
        gutter = 0.24 * inch
        column_width = (
            page_width - self.leftMargin - self.rightMargin - gutter
        ) / 2
        header_y = 7.02 * inch
        first_page_frames = [
            Frame(
                self.leftMargin,
                header_y,
                page_width - self.leftMargin - self.rightMargin,
                page_height - self.topMargin - header_y,
                id="masthead",
                leftPadding=2,
                rightPadding=2,
                topPadding=2,
                bottomPadding=2,
            ),
            Frame(
                self.leftMargin,
                self.bottomMargin,
                column_width,
                6.28 * inch,
                id="first_left",
                leftPadding=0,
                rightPadding=0,
                topPadding=2,
                bottomPadding=2,
            ),
            Frame(
                self.leftMargin + column_width + gutter,
                self.bottomMargin,
                column_width,
                6.28 * inch,
                id="first_right",
                leftPadding=0,
                rightPadding=0,
                topPadding=2,
                bottomPadding=2,
            ),
        ]
        later_page_frames = [
            Frame(
                self.leftMargin,
                self.bottomMargin,
                column_width,
                page_height - self.topMargin - self.bottomMargin,
                id="left",
                leftPadding=0,
                rightPadding=0,
                topPadding=2,
                bottomPadding=2,
            ),
            Frame(
                self.leftMargin + column_width + gutter,
                self.bottomMargin,
                column_width,
                page_height - self.topMargin - self.bottomMargin,
                id="right",
                leftPadding=0,
                rightPadding=0,
                topPadding=2,
                bottomPadding=2,
            ),
        ]
        figure_page_frames = [
            Frame(
                self.leftMargin,
                self.bottomMargin,
                page_width - self.leftMargin - self.rightMargin,
                page_height - self.topMargin - self.bottomMargin,
                id="figure_page",
                leftPadding=0,
                rightPadding=0,
                topPadding=2,
                bottomPadding=2,
            )
        ]
        self.addPageTemplates(
            [
                PageTemplate(
                    id="First", frames=first_page_frames, onPage=self.decorate
                ),
                PageTemplate(
                    id="Later", frames=later_page_frames, onPage=self.decorate
                ),
                PageTemplate(
                    id="Figures", frames=figure_page_frames, onPage=self.decorate
                ),
            ]
        )

    def decorate(self, canvas, document) -> None:
        canvas.saveState()
        page_width, page_height = letter
        canvas.setStrokeColor(colors.HexColor("#c3d5e2"))
        canvas.setLineWidth(0.4)
        canvas.line(
            self.leftMargin,
            0.34 * inch,
            page_width - self.rightMargin,
            0.34 * inch,
        )
        canvas.setFont("TNR", 7.5)
        canvas.setFillColor(colors.HexColor("#526777"))
        canvas.drawString(
            self.leftMargin,
            0.20 * inch,
            "CareAI | Research and education prototype | Synthetic evaluation only",
        )
        canvas.drawRightString(
            page_width - self.rightMargin, 0.20 * inch, str(document.page)
        )
        if document.page > 1:
            canvas.setFont("TNR-Italic", 7.5)
            canvas.drawRightString(
                page_width - self.rightMargin,
                page_height - 0.32 * inch,
                "Federated-learning software prototype",
            )
        canvas.restoreState()


def table_flowable(lines: list[str]) -> Table:
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if all(
            re.fullmatch(r":?-{3,}:?", cell.replace(" ", ""))
            for cell in cells
        ):
            continue
        rows.append(
            [Paragraph(markup(cell), STYLES["table"]) for cell in cells]
        )
    columns = max(map(len, rows))
    usable_width = 3.57 * inch
    widths = [usable_width / columns] * columns
    if columns == 4:
        widths = [0.90 * inch] + [(usable_width - 0.90 * inch) / 3] * 3
    elif columns == 5:
        widths = [1.20 * inch] + [(usable_width - 1.20 * inch) / 4] * 4
    elif columns == 6:
        widths = [0.78 * inch] + [(usable_width - 0.78 * inch) / 5] * 5
    table = Table(
        rows, colWidths=widths, repeatRows=1, hAlign="LEFT", splitByRow=1
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7f0f6")),
                ("TEXTCOLOR", (0, 0), (-1, 0), BLUE),
                ("FONTNAME", (0, 0), (-1, 0), "TNR-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#9bb1c0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def add_centered_lines(
    drawing: Drawing,
    center_x: float,
    top_y: float,
    lines: list[str],
    *,
    font_size: float = 7,
    color=colors.HexColor("#244257"),
) -> None:
    for line_index, line in enumerate(lines):
        drawing.add(
            String(
                center_x,
                top_y - (line_index * (font_size + 2)),
                line,
                textAnchor="middle",
                fontName="TNR",
                fontSize=font_size,
                fillColor=color,
            )
        )


def protocol_drawing() -> Drawing:
    drawing = Drawing(260, 166)
    node_fill = colors.HexColor("#edf7ff")
    node_stroke = colors.HexColor("#17629a")
    node_specs = [
        (3, "Local site", ["Confirmed data", "stay local"]),
        (67, "Training", ["Site adapter", "updates model"]),
        (131, "Site SDK", ["Encrypts weighted", "parameters/count"]),
        (195, "Coordinator", ["Aggregates updates", "creates version"]),
    ]
    for x, title, details in node_specs:
        fill = colors.HexColor("#fff6e9") if title == "Coordinator" else node_fill
        drawing.add(
            Rect(
                x,
                56,
                60,
                77,
                rx=5,
                ry=5,
                fillColor=fill,
                strokeColor=node_stroke,
                strokeWidth=1,
            )
        )
        add_centered_lines(
            drawing, x + 30, 112, [title], font_size=7.2,
            color=colors.HexColor("#123b5d"),
        )
        add_centered_lines(drawing, x + 30, 91, details, font_size=6.2)
    for start_x, end_x in [(63, 65), (127, 129), (191, 193)]:
        drawing.add(
            Line(
                start_x,
                94,
                end_x + 7,
                94,
                strokeColor=BLUE,
                strokeWidth=1.2,
            )
        )
        drawing.add(
            Polygon(
                [end_x + 7, 94, end_x + 2, 97, end_x + 2, 91],
                fillColor=BLUE,
                strokeColor=BLUE,
            )
        )
    drawing.add(
        String(
            130,
            43,
            "HTTPS carries ciphertexts; raw examples are not sent in this update.",
            textAnchor="middle",
            fontName="TNR",
            fontSize=6.8,
            fillColor=colors.HexColor("#244257"),
        )
    )
    drawing.add(
        Rect(
            4,
            3,
            252,
            27,
            rx=4,
            ry=4,
            fillColor=colors.HexColor("#fff8ec"),
            strokeColor=colors.HexColor("#d79b42"),
            strokeWidth=0.8,
        )
    )
    add_centered_lines(
        drawing,
        130,
        20,
        [
            "Caveat: the backend process holds the private key.",
            "The separate synthetic benchmark is in-process and unencrypted.",
        ],
        font_size=6.4,
        color=colors.HexColor("#7a3d00"),
    )
    return drawing


def benchmark_drawing() -> Drawing:
    drawing = Drawing(260, 166)
    plot_left = 35
    plot_bottom = 31
    plot_width = 218
    plot_height = 100
    methods = [
        ("Local", 0.659259, 0.152695, 0.596823, 0.173556),
        ("FedAvg", 0.748611, 0.166296, 0.739194, 0.168976),
        ("FedProx", 0.745833, 0.167083, 0.735542, 0.170381),
        ("Central", 0.752778, 0.161923, 0.743451, 0.163726),
    ]
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = plot_bottom + tick * plot_height
        drawing.add(
            Line(
                plot_left,
                y,
                plot_left + plot_width,
                y,
                strokeColor=colors.HexColor("#d5dee4"),
                strokeWidth=0.45,
            )
        )
        drawing.add(
            String(
                plot_left - 4,
                y - 2,
                f"{tick:.2f}",
                textAnchor="end",
                fontName="TNR",
                fontSize=6.5,
                fillColor=colors.HexColor("#344e60"),
            )
        )
    drawing.add(
        Rect(115, 149, 8, 7, fillColor=PLOT_ACCURACY, strokeColor=PLOT_ACCURACY)
    )
    drawing.add(
        String(
            126, 149, "Accuracy", fontName="TNR", fontSize=6.8,
            fillColor=colors.HexColor("#344e60"),
        )
    )
    drawing.add(
        Rect(178, 149, 8, 7, fillColor=PLOT_F1, strokeColor=PLOT_F1)
    )
    drawing.add(
        String(
            189, 149, "Macro-F1", fontName="TNR", fontSize=6.8,
            fillColor=colors.HexColor("#344e60"),
        )
    )
    group_step = 52
    bar_width = 12
    for group_index, (label, accuracy, accuracy_sd, f1, f1_sd) in enumerate(methods):
        group_x = 48 + group_index * group_step
        for offset, mean, standard_deviation, fill in (
            (0, accuracy, accuracy_sd, PLOT_ACCURACY),
            (15, f1, f1_sd, PLOT_F1),
        ):
            x = group_x + offset
            mean_y = plot_bottom + mean * plot_height
            drawing.add(
                Rect(
                    x,
                    plot_bottom,
                    bar_width,
                    mean * plot_height,
                    fillColor=fill,
                    strokeColor=fill,
                )
            )
            lower = max(0.0, mean - standard_deviation)
            upper = min(1.0, mean + standard_deviation)
            low_y = plot_bottom + lower * plot_height
            high_y = plot_bottom + upper * plot_height
            center_x = x + bar_width / 2
            drawing.add(
                Line(center_x, low_y, center_x, high_y, strokeColor=colors.HexColor("#303b44"), strokeWidth=0.8)
            )
            drawing.add(
                Line(center_x - 3, low_y, center_x + 3, low_y, strokeColor=colors.HexColor("#303b44"), strokeWidth=0.8)
            )
            drawing.add(
                Line(center_x - 3, high_y, center_x + 3, high_y, strokeColor=colors.HexColor("#303b44"), strokeWidth=0.8)
            )
        drawing.add(
            String(
                group_x + 14,
                18,
                label,
                textAnchor="middle",
                fontName="TNR",
                fontSize=6.6,
                fillColor=colors.HexColor("#243c4c"),
            )
        )
    drawing.add(
        String(
            130,
            5,
            "Whiskers: +/- population SD; three synthetic repeats",
            textAnchor="middle",
            fontName="TNR-Italic",
            fontSize=6.4,
            fillColor=colors.HexColor("#6b4b24"),
        )
    )
    return drawing


def figure_plate() -> list:
    page_width = letter[0] - 1.10 * inch
    architecture = Image(str(DOCS / "system-architecture-overview.png"))
    scale = min(page_width / architecture.imageWidth, 3.85 * inch / architecture.imageHeight)
    architecture.drawWidth = architecture.imageWidth * scale
    architecture.drawHeight = architecture.imageHeight * scale
    figure_width = (page_width - 12) / 2
    captions = [
        Paragraph(
            "<b>Figure 2.</b> Site-client update path. Raw examples remain at the site; the current coordinator process holds the round private key. The benchmark path is separate and unencrypted.",
            STYLES["caption"],
        ),
        Paragraph(
            "<b>Figure 3.</b> Generated held-out accuracy and macro-F1. Bars show mean scores; whiskers show population standard deviations across three synthetic repeats, not clinical estimates.",
            STYLES["caption"],
        ),
    ]
    lower_figures = Table(
        [
            [protocol_drawing(), benchmark_drawing()],
            captions,
        ],
        colWidths=[figure_width, figure_width],
        hAlign="LEFT",
    )
    lower_figures.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return [
        NextPageTemplate("Figures"),
        PageBreak(),
        Paragraph("SYSTEM ARCHITECTURE AND EXPERIMENT FIGURES", STYLES["h1"]),
        Paragraph(
            "<b>Figure 1.</b> CareAI application architecture and workflows. "
            "This system diagram describes the software prototype, not a "
            "clinical deployment topology or validated security boundary.",
            STYLES["caption"],
        ),
        architecture,
        Spacer(1, 8),
        lower_figures,
        NextPageTemplate("Later"),
        PageBreak(),
    ]


def build_story(text: str) -> list:
    lines = text.splitlines()
    story = []
    index = 0
    in_header = True
    while index < len(lines):
        line = lines[index].rstrip()
        if not line.strip():
            index += 1
            continue
        if line.startswith("# "):
            story.append(Paragraph(markup(line[2:]), STYLES["title"]))
            index += 1
            continue
        if line.startswith(
            (
                "**Authors:**",
                "**Corresponding author:**",
                "**Manuscript type:**",
                "**Version:**",
            )
        ):
            story.append(Paragraph(markup(line), STYLES["authors"]))
            index += 1
            continue
        if line.startswith("> "):
            story.append(
                Paragraph("<i>" + markup(line[2:]) + "</i>", STYLES["caption"])
            )
            index += 1
            continue
        if line == "## Abstract":
            story.append(Paragraph("ABSTRACT", STYLES["h1"]))
            index += 1
            continue
        if line.startswith("**Keywords:**"):
            story.append(Paragraph(markup(line), STYLES["keywords"]))
            index += 1
            continue
        if line.startswith("## "):
            if in_header:
                story.extend([FrameBreak(), NextPageTemplate("Later")])
                in_header = False
            story.append(
                Paragraph(markup(line[3:]).upper(), STYLES["h1"])
            )
            index += 1
            continue
        if line.startswith("### "):
            story.append(Paragraph(markup(line[4:]), STYLES["h2"]))
            index += 1
            continue
        if line.startswith("**Figure 1.**"):
            story.extend(figure_plate())
            index += 1
            while index < len(lines):
                next_line = lines[index].strip()
                if (
                    not next_line
                    or next_line.startswith("![")
                    or next_line.startswith(("**Figure 2.**", "**Figure 3.**"))
                ):
                    index += 1
                    continue
                break
            continue
        if line.startswith("**Table "):
            story.append(Paragraph(markup(line), STYLES["caption"]))
            index += 1
            continue
        if line.startswith("!["):
            index += 1
            continue
        if line.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.extend([table_flowable(table_lines), Spacer(1, 5)])
            continue
        if (
            line.startswith("\\[")
            or line.startswith("\\]")
            or "w_{\\mathrm{global}}" in line
        ):
            if "w_{\\mathrm{global}}" in line:
                story.append(
                    Paragraph(
                        "w_global = (sum over sites k of n_k * w_k) / "
                        "(sum over sites k of n_k)",
                        STYLES["equation"],
                    )
                )
            index += 1
            continue
        if re.match(r"^\d+\.\s+", line):
            story.append(
                Paragraph(
                    markup(line),
                    ParagraphStyle(
                        "NumberedItem",
                        parent=STYLES["body"],
                        leftIndent=10,
                        firstLineIndent=-10,
                    ),
                )
            )
            index += 1
            continue
        if line.startswith("- "):
            story.append(
                Paragraph(
                    "- " + markup(line[2:]),
                    ParagraphStyle(
                        "BulletItem",
                        parent=STYLES["body"],
                        leftIndent=10,
                        firstLineIndent=-10,
                    ),
                )
            )
            index += 1
            continue

        parts = [line]
        index += 1
        while index < len(lines):
            next_line = lines[index].rstrip()
            if (
                not next_line.strip()
                or next_line.startswith(("#", "|", "![", "> ", "- "))
                or re.match(r"^\d+\.\s+", next_line)
                or next_line.startswith(("**Table ", "**Figure 1."))
            ):
                break
            parts.append(next_line)
            index += 1
        paragraph = " ".join(parts)
        if re.match(r"^\[\d+\]", line):
            style = STYLES["refs"]
        else:
            style = STYLES["abstract"] if in_header else STYLES["body"]
        story.append(Paragraph(markup(paragraph), style))
    return story


def main() -> None:
    register_fonts()
    manuscript = SOURCE.read_text(encoding="utf-8")
    document = ManuscriptDocument(OUTPUT)
    document.build(build_story(manuscript))
    print(
        f"Rendered {OUTPUT} ({document.page} pages; "
        f"{len(manuscript.split())} source words)."
    )


if __name__ == "__main__":
    main()
