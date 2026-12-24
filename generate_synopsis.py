import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Line, Rect, String

# Register Times New Roman from Windows Fonts if available
FONT_REG = "Times-Roman"
FONT_BOLD = "Times-Bold"

win_fonts = r"C:\Windows\Fonts"
if os.path.exists(os.path.join(win_fonts, "times.ttf")) and os.path.exists(
    os.path.join(win_fonts, "timesbd.ttf")
):
    pdfmetrics.registerFont(TTFont("TNR", os.path.join(win_fonts, "times.ttf")))
    pdfmetrics.registerFont(TTFont("TNR-Bold", os.path.join(win_fonts, "timesbd.ttf")))
    FONT_REG = "TNR"
    FONT_BOLD = "TNR-Bold"


def draw_page_border(canvas, doc):
    """Thin page border on every page."""
    canvas.saveState()
    w, h = A4
    box = 0.55 * inch
    canvas.setStrokeColor(colors.black)
    canvas.setLineWidth(0.75)
    canvas.rect(box, box, w - 2 * box, h - 2 * box)
    canvas.restoreState()


def build_er_diagram() -> Drawing:
    d = Drawing(400, 170)
    entities = [
        (10, 120, 85, 28, "USERS"),
        (145, 120, 90, 28, "TEACHERS"),
        (285, 120, 100, 28, "DEPARTMENTS"),
        (10, 65, 85, 28, "STUDENTS"),
        (145, 65, 90, 28, "CLASSES"),
        (285, 65, 100, 28, "COURSES"),
        (10, 10, 110, 28, "ATTENDANCE_RECS"),
        (145, 10, 110, 28, "ATTENDANCE_SESS"),
        (285, 10, 100, 28, "SUBJECTS"),
    ]
    for x, y, w, h, label in entities:
        d.add(Rect(x, y, w, h, fillColor=colors.white, strokeColor=colors.black, strokeWidth=0.9))
        d.add(String(x + w / 2, y + 10, label, fontName=FONT_BOLD, fontSize=7.5, textAnchor="middle"))

    lines = [
        (95, 134, 145, 134),
        (235, 134, 285, 134),
        (52, 120, 52, 93),
        (95, 79, 145, 79),
        (235, 79, 285, 79),
        (335, 120, 335, 93),
        (52, 65, 52, 38),
        (120, 24, 145, 24),
        (190, 65, 190, 38),
        (255, 24, 285, 24),
        (335, 65, 335, 38),
    ]
    for x1, y1, x2, y2 in lines:
        d.add(Line(x1, y1, x2, y2, strokeColor=colors.black, strokeWidth=0.8))
    return d


def build_dfd_diagram() -> Drawing:
    d = Drawing(400, 135)
    nodes = [
        (10, 80, 90, 28, "Admin / Teacher"),
        (145, 72, 105, 44, "Smart Attendance\nSystem"),
        (295, 80, 90, 28, "Student Portal"),
        (145, 10, 105, 28, "SQLite Database"),
    ]
    for x, y, w, h, label in nodes:
        if "\n" in label:
            d.add(Rect(x, y, w, h, rx=6, ry=6, fillColor=colors.white, strokeColor=colors.black, strokeWidth=0.9))
            p1, p2 = label.split("\n")
            d.add(String(x + w / 2, y + 24, p1, fontName=FONT_BOLD, fontSize=7.5, textAnchor="middle"))
            d.add(String(x + w / 2, y + 12, p2, fontName=FONT_BOLD, fontSize=7.5, textAnchor="middle"))
        else:
            d.add(Rect(x, y, w, h, fillColor=colors.white, strokeColor=colors.black, strokeWidth=0.9))
            d.add(String(x + w / 2, y + 10, label, fontName=FONT_BOLD, fontSize=7.5, textAnchor="middle"))

    d.add(Line(100, 94, 145, 94, strokeColor=colors.black, strokeWidth=0.8))
    d.add(Line(250, 94, 295, 94, strokeColor=colors.black, strokeWidth=0.8))
    d.add(Line(197, 72, 197, 38, strokeColor=colors.black, strokeWidth=0.8))
    return d


def generate_synopsis_pdf(output_path: str):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        topMargin=1.0 * inch,
        bottomMargin=1.0 * inch,
        leftMargin=1.5 * inch,
        rightMargin=1.0 * inch,
    )

    st_heading = ParagraphStyle(
        "Heading", fontName=FONT_BOLD, fontSize=14, leading=21, spaceBefore=8, spaceAfter=4, alignment=TA_LEFT
    )
    st_sub = ParagraphStyle(
        "Sub", fontName=FONT_BOLD, fontSize=12, leading=18, leftIndent=18, spaceBefore=2, spaceAfter=2, alignment=TA_LEFT
    )
    st_body = ParagraphStyle(
        "Body", fontName=FONT_REG, fontSize=12, leading=18, spaceAfter=4, alignment=TA_JUSTIFY
    )
    st_body_indent = ParagraphStyle(
        "BodyIndent", fontName=FONT_REG, fontSize=12, leading=18, leftIndent=18, spaceAfter=3, alignment=TA_JUSTIFY
    )
    st_c14 = ParagraphStyle("C14", fontName=FONT_BOLD, fontSize=14, leading=21, alignment=TA_CENTER)
    st_c12 = ParagraphStyle("C12", fontName=FONT_BOLD, fontSize=12, leading=18, alignment=TA_CENTER)

    story = []

    # ==================== PAGE 1: EXACT TITLE PAGE ====================
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("DEPARTMENT OF COMPUTER SCIENCE, IT &amp; ANIMATION", ParagraphStyle(
        "Dept1", fontName=FONT_BOLD, fontSize=16, leading=24, alignment=TA_CENTER, textColor=colors.HexColor("#4F6228")
    )))
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph("A PROJECT SYNOPSIS", ParagraphStyle(
        "Syn1", fontName=FONT_BOLD, fontSize=14, leading=21, alignment=TA_CENTER, textColor=colors.HexColor("#333333")
    )))
    story.append(Paragraph("On", st_c12))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("SMART ATTENDANCE &amp; PERCENTAGE CHECKER", ParagraphStyle(
        "TitleBlue", fontName=FONT_BOLD, fontSize=15, leading=22, alignment=TA_CENTER, textColor=colors.HexColor("#0070C0")
    )))
    story.append(Spacer(1, 0.35 * inch))

    story.append(Paragraph("Guided by", ParagraphStyle("Red1", fontName=FONT_BOLD, fontSize=13, leading=20, alignment=TA_CENTER, textColor=colors.HexColor("#FF0000"))))
    story.append(Paragraph("Mr. G. M. Krishnapakshi (Guide Name)", st_c12))
    story.append(Spacer(1, 0.35 * inch))

    story.append(Paragraph("Submitted by", ParagraphStyle("Red2", fontName=FONT_BOLD, fontSize=13, leading=20, alignment=TA_CENTER, textColor=colors.HexColor("#FF0000"))))
    story.append(Paragraph("Student Name (Roll No-)", st_c12))
    story.append(Paragraph("Student Name (Roll No-)", st_c12))
    story.append(Spacer(1, 0.25 * inch))

    story.append(Paragraph("BCA (Sci.) III Year VI Semester", st_c12))
    story.append(Paragraph("Academic Year 2025-2026", st_c12))
    story.append(Spacer(1, 0.35 * inch))

    story.append(Paragraph("Submitted To", ParagraphStyle("Red3", fontName=FONT_BOLD, fontSize=13, leading=20, alignment=TA_CENTER, textColor=colors.HexColor("#FF0000"))))
    story.append(Paragraph("Department of Computer Science, IT &amp; Animation", st_c12))
    story.append(Paragraph("Deogiri College, Chhatrapati Sambhajinagar-431005.", st_c12))
    story.append(PageBreak())

    # ==================== PAGE 2: EXACT PROJECT ALLOTMENT LETTER ====================
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Department of Computer Science, IT &amp; Animation", st_c14))
    story.append(Paragraph("Deogiri College, Chhatrapati Sambhajinagar-431005.", st_c14))
    story.append(Spacer(1, 1.2 * inch))
    story.append(Paragraph("Project Allotment Letter", ParagraphStyle("AllotH", fontName=FONT_BOLD, fontSize=14, leading=21, alignment=TA_CENTER)))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(
        'This is to declare that the Project entitled <font color="#FF0000"><b>“Smart Attendance &amp; Percentage Checker”</b></font> '
        "has been allotted to <b>‘Student Name 1’</b>, <b>‘Student Name 2’</b> in partial fulfillment of the degree of "
        "<b>BCA(Science)</b> of Dr. B. A. M. University during the academic year 2025-2026.",
        st_body,
    ))
    story.append(Spacer(1, 1.6 * inch))
    sig_table = Table(
        [
            ["Project Guide", "In-charge", "HOD"],
            ["Ms. M. S. Darekar", "Dr. Rajashri A. Joshi", "Dr. Ritesh A. Magre"],
        ],
        colWidths=[1.8 * inch, 1.8 * inch, 1.8 * inch],
    )
    sig_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
        ("FONTNAME", (0, 1), (-1, 1), FONT_REG),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(sig_table)
    story.append(PageBreak())

    # ==================== PAGE 3: EXACT INDEX ====================
    story.append(Paragraph("INDEX", ParagraphStyle("IdxTitle", fontName=FONT_BOLD, fontSize=14, leading=21, alignment=TA_CENTER)))
    story.append(Spacer(1, 0.2 * inch))
    index_data = [
        ["Sr.No.", "Title", "Page\nNo."],
        ["1.", "INTRODUCTION", "4"],
        ["2.", "OBJECTIVE", "4"],
        ["3.", "MODIFICATION & IMPROVEMENT OVER EXISTING\nSYSTEM", "4"],
        ["4.", "SCOPE OF PROJECT", "4"],
        ["5.", "PROJECT REQUIREMENT SPECIFICATION", "4"],
        ["6.", "FRONTEND", "5"],
        ["7.", "BACKEND", "5"],
        ["8.", "FORMS", "5"],
        ["9.", "TABLES", "5"],
        ["10.", "DIAGRAMS", "6"],
    ]
    idx_table = Table(index_data, colWidths=[0.7 * inch, 4.0 * inch, 0.75 * inch])
    idx_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.75, colors.black),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(idx_table)
    story.append(PageBreak())

    # ==================== PAGE 4+: EXACT 10 SECTIONS WITH OUR PROJECT DATA ====================
    story.append(Paragraph("1. INTRODUCTION", st_heading))
    story.append(Paragraph(
        "Smart Attendance &amp; Percentage Checker is a web-based attendance management system for colleges "
        "that records daily attendance, calculates attendance percentages, checks 75% eligibility, and generates reports.",
        st_body_indent,
    ))

    story.append(Paragraph("2. OBJECTIVE", st_heading))
    story.append(Paragraph(
        "To automate student attendance tracking, eliminate manual register errors, identify students below 75% "
        "and 60% thresholds, and provide role-based dashboards for Admin, Teacher, and Student users.",
        st_body_indent,
    ))

    story.append(Paragraph("3. MODIFICATION &amp; IMPROVEMENT OVER EXISTING SYSTEM", st_heading))
    story.append(Paragraph("a) Present State", st_sub))
    story.append(Paragraph(
        "Attendance is maintained on paper registers and manual sheets, making percentage calculation and defaulter identification slow and error-prone.",
        st_body_indent,
    ))
    story.append(Paragraph("b) After Implementation", st_sub))
    story.append(Paragraph(
        "Digital attendance marking prevents duplicates, excludes holidays, computes 75% eligibility automatically, and exports PDF, Excel, and CSV reports.",
        st_body_indent,
    ))

    story.append(Paragraph("4. SCOPE OF PROJECT", st_heading))
    story.append(Paragraph(
        "Includes Admin, Teacher, and Student logins; student/teacher/academic management; daily attendance; "
        "percentage checker; low-attendance alerts; PDF/Excel/CSV reports; and SmartAttend AI assistant.",
        st_body_indent,
    ))

    story.append(Paragraph("5. PROJECT REQUIREMENT SPECIFICATION:", st_heading))
    story.append(Paragraph("c) Hardware Requirement", st_sub))
    story.append(Paragraph("Intel Core i3 or higher, 4 GB RAM, 500 MB free disk space.", st_body_indent))
    story.append(Paragraph("d) Software Requirement", st_sub))
    story.append(Paragraph("Windows/Linux/macOS, Python 3.10+, Flask, SQLite, SQLAlchemy, ReportLab, OpenPyXL, Pandas.", st_body_indent))

    story.append(PageBreak())

    story.append(Paragraph("6. FRONTEND:", st_heading))
    story.append(Paragraph("1. HTML", st_sub))
    story.append(Paragraph("2. CSS", st_sub))
    story.append(Paragraph("3. JavaScript (Bootstrap 5 &amp; Chart.js)", st_sub))

    story.append(Paragraph("7. BACKEND:", st_heading))
    story.append(Paragraph("1. Python (Flask Framework)", st_sub))
    story.append(Paragraph("2. SQLite (SQLAlchemy ORM)", st_sub))

    story.append(Paragraph("8. FORMS:", st_heading))
    for item in [
        "1. Login &amp; Profile / Change Password Form",
        "2. Student Registration, Edit &amp; CSV/Excel Import Form",
        "3. Teacher Registration &amp; Assignment Form",
        "4. Department, Course, Class, Semester &amp; Subject Forms",
        "5. Daily Attendance Marking &amp; Edit Form",
        "6. Report Filter &amp; Export Form",
        "7. System Settings Form",
    ]:
        story.append(Paragraph(item, st_body_indent))

    story.append(Paragraph("9. TABLES:", st_heading))
    story.append(Paragraph(
        "users, students, teachers, departments, courses, classes, academic_years, semesters, subjects, "
        "teacher_assignments, attendance_sessions, attendance_records, system_settings.",
        st_body_indent,
    ))

    story.append(Paragraph("10. DIAGRAMS:", st_heading))
    story.append(Paragraph("1. E-R Diagram", st_sub))
    story.append(build_er_diagram())
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("2. Data Flow Diagram", st_sub))
    story.append(build_dfd_diagram())

    doc.build(story, onFirstPage=draw_page_border, onLaterPages=draw_page_border)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "exports", "Project_Synopsis_Smart_Attendance.pdf")
    generate_synopsis_pdf(out)
    print("Generated:", out)
