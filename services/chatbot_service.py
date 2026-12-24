import re
from typing import Dict, List
from sqlalchemy import func

from extensions import db
from models import AttendanceRecord, AttendanceSession, ClassRoom, Student, Subject, User
from services.ai_service import generate_ai_response
from services.attendance_service import get_allowed_class_ids, get_dashboard_data
from services.chart_explanation import explain_chart
from services.percentage_service import (
    calculate_required_consecutive_classes,
    classify_eligibility,
    get_attendance_thresholds,
    get_bulk_students_attendance,
    get_student_attendance_summary,
    get_student_subject_breakdown,
)

WELCOME_MESSAGE = (
    "Hello! I am SmartAttend AI. I can help you understand attendance statistics, "
    "explain dashboard charts, check attendance percentages, find low-attendance students, "
    "and guide you through the application. How can I help you today?"
)

SUGGESTED_QUESTIONS = [
    "Explain My Dashboard",
    "Explain This Chart",
    "Check 75% Attendance",
    "Find Low Attendance Students",
    "Calculate Attendance",
    "Explain Reports",
    "How Does This System Work?",
]


def _try_percentage_calculation(text: str) -> str | None:
    """Parse queries like '40 out of 50' or '40/50' and compute percentage + 75% eligibility."""
    patterns = [
        r"(\d+)\s*(?:out\s*of|of|/)\s*(\d+)",
        r"attended\s+(\d+)\s+(?:classes\s+)?(?:out\s+of|in)\s+(\d+)",
        r"present\s*[:=]?\s*(\d+)\D+total\s*[:=]?\s*(\d+)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            present = int(m.group(1))
            total = int(m.group(2))
            if total <= 0:
                return "Total classes must be greater than 0 to calculate an attendance percentage."
            if present > total:
                return f"Present classes ({present}) cannot exceed total conducted classes ({total})."

            thresholds = get_attendance_thresholds()
            min_pct = thresholds["min_eligibility_percent"]
            crit_pct = thresholds["critical_attendance_percent"]
            pct = round((present / total) * 100.0, 2)
            elig = classify_eligibility(pct, total, min_pct, crit_pct)
            needed = calculate_required_consecutive_classes(present, total, min_pct)

            extra_line = (
                f"Status: {elig['status']} because attendance is at or above {int(min_pct)}%."
                if needed == 0
                else (
                    f"Status: {elig['status']} (below {int(min_pct)}%). "
                    f"The student must attend {needed} additional consecutive classes without missing any to reach {int(min_pct)}%."
                )
            )
            return (
                f"Let's calculate:\n\n"
                f"Present Classes = {present}\n"
                f"Total Classes = {total}\n"
                f"Attendance Percentage = ({present} / {total}) × 100 = {pct}%\n\n"
                f"{extra_line}"
            )
    return None


def _guide_response(q: str) -> str | None:
    """Step-by-step instructions for every application module."""
    if any(k in q for k in ["how does this system work", "how it works", "system work"]):
        return (
            "Here is how Smart Attendance works:\n"
            "1. Administrators set up Departments, Courses, Classes, Subjects, Teachers, and Students.\n"
            "2. Teachers (or Admins) open Attendance -> Mark Attendance, select the class, subject, and date, and mark students Present, Absent, or Leave.\n"
            "3. Python processes finalized, non-holiday sessions and stores records in SQLite.\n"
            "4. The Percentage Checker, Low Attendance Alerts (<75%), Dashboard Charts, and PDF/Excel/CSV Reports update automatically."
        )
    if "add" in q and "student" in q:
        return (
            "To add a new student (Admin only):\n"
            "1. Click Students in the left sidebar.\n"
            "2. Click Add Student (or Import to bulk-upload a CSV/Excel file).\n"
            "3. Enter Student ID, unique Roll Number, Full Name, Course, and Class.\n"
            "4. Click Save Student."
        )
    if ("register" in q or "add" in q) and "teacher" in q:
        return (
            "To register a teacher (Admin only):\n"
            "1. Go to Teachers in the sidebar and click Add Teacher.\n"
            "2. Fill in Employee ID, Full Name, Login Username, Email, Password, and Department.\n"
            "3. Assign classes and subjects to the teacher under Subjects -> Assign Teacher to Class & Subject."
        )
    if "create" in q and "class" in q:
        return (
            "To create a class (Admin only):\n"
            "1. Open Courses & Classes in the sidebar.\n"
            "2. Use the Add Class form, choose the Course, Semester, Academic Year, and Section.\n"
            "3. Click Add Class."
        )
    if "add" in q and "subject" in q:
        return (
            "To add a subject (Admin only):\n"
            "1. Open Subjects in the sidebar.\n"
            "2. Fill in Subject Code, Name, Course, Semester, and Credits in the Add Subject form.\n"
            "3. Click Add Subject, then assign a teacher using the form below it."
        )
    if "mark attendance" in q or "take attendance" in q:
        return (
            "To mark daily attendance:\n"
            "1. Click Attendance in the sidebar.\n"
            "2. Select Academic Year, Course, Class, Semester, Subject, and Date, then click Load Students.\n"
            "3. Mark students individually or use Mark All Present / Mark All Absent.\n"
            "4. Keep 'Finalize Session' checked so it counts toward percentages, then click Save Attendance."
        )
    if "edit attendance" in q:
        return (
            "To edit attendance:\n"
            "1. Go to Attendance -> Attendance History.\n"
            "2. Find the session and click Edit (available to Admins and Teachers with edit permission).\n"
            "3. Update student statuses and click Update Attendance."
        )
    if ("generate" in q or "explain" in q) and "report" in q or "export" in q and "excel" in q:
        return (
            "To generate and export reports:\n"
            "1. Open Reports in the sidebar.\n"
            "2. Choose a Report Type (Daily, Weekly, Monthly, Student-wise, Subject-wise, Class-wise, Low Attendance, or Overall) and optional filters.\n"
            "3. Click Generate to preview live database records, then click Export PDF, Export Excel, Export CSV, or Print Report."
        )
    return None


WEBSITE_KB = [
    {
        "keywords": ["what can this website do", "about website", "modules", "capabilities", "all features"],
        "answer": (
            "Smart Attendance & Percentage Checker is a complete college attendance management portal with:\n"
            "• Role-based portals for Administrators, Faculty (Teachers), and Students\n"
            "• Live Analytics Dashboard with 4 interactive Chart.js charts & 'Explain This Chart'\n"
            "• Student & Teacher Management (CRUD, search/filter, CSV/Excel import & export)\n"
            "• Academic Setup (Departments, Courses, Classes, Semesters, Academic Years, Subjects, Assignments)\n"
            "• Daily Attendance Marking (Present/Absent/Leave, bulk mark, duplicate prevention, holiday exclusion)\n"
            "• 75% Eligibility & Percentage Checker + consecutive classes calculator\n"
            "• Low Attendance Alert System (<75% and Critical <60%)\n"
            "• 8 Report Types with PDF, Excel, CSV, and Print exports\n"
            "• SmartAttend AI assistant"
        ),
    },
    {
        "keywords": ["role", "roles", "permission", "permissions", "who can", "admin", "teacher", "student role", "access"],
        "answer": (
            "The website has three user roles:\n"
            "1. Administrator: Full access to manage teachers, students, departments, courses, classes, subjects, assignments, settings, all attendance, and institutional reports.\n"
            "2. Teacher (Faculty): Accesses assigned classes and subjects only; marks/edits daily attendance (if permitted), checks percentages, views low-attendance alerts, and generates class reports.\n"
            "3. Student: Accesses their personal Attendance Portal showing overall %, subject-wise breakdown, recent history, and classes needed for 75%."
        ),
    },
    {
        "keywords": ["login", "sign in", "demo", "credentials", "password", "forgot", "change password", "profile"],
        "answer": (
            "Login & Profile Details:\n"
            "• You can sign in using your username or email on the Login page.\n"
            "• Demo accounts: Admin (`admin` / `admin123`), Faculty (`prof.deshmukh` / `teacher123`), Student (`stu.ishaan` / `student123`).\n"
            "• To update your name, email, or password, click your name in the top-right corner and select My Profile."
        ),
    },
    {
        "keywords": ["import", "csv", "excel", "bulk upload", "upload students"],
        "answer": (
            "To bulk-import students:\n"
            "1. Go to Students in the sidebar and click Import.\n"
            "2. Upload a .csv or .xlsx file with columns: student_id, roll_number, full_name (optional: gender, email, mobile_number).\n"
            "3. Choose the target class and click Import Now. Duplicate Student IDs or Roll Numbers in the same class are safely skipped."
        ),
    },
    {
        "keywords": ["export", "pdf", "print", "download", "report types", "reports"],
        "answer": (
            "The Reports module supports 8 report types: Daily, Weekly, Monthly, Student-wise, Subject-wise, Class-wise, Low Attendance, and Overall.\n"
            "You can filter by Date Range, Academic Year, Course, Class, Semester, Subject, or Student, and export to PDF, Excel (.xlsx), CSV, or Print directly."
        ),
    },
    {
        "keywords": ["holiday", "draft", "finalized", "unscheduled", "leave", "count leave"],
        "answer": (
            "Attendance Session Rules:\n"
            "• Only Finalized, non-Holiday sessions are counted in attendance percentage calculations.\n"
            "• Holidays and unfinalized (Draft) sessions are excluded automatically.\n"
            "• 'Leave' status can be enabled/disabled in Settings, and Admins can configure whether Leave counts as Present."
        ),
    },
    {
        "keywords": ["settings", "threshold", "critical", "60%", "75%", "institution name", "configure"],
        "answer": (
            "In Settings (Admin-editable), you can configure:\n"
            "• Institution Name (shown across the sidebar, login page, and titles)\n"
            "• Minimum Eligibility Percentage (default: 75%)\n"
            "• Critical Attendance Percentage (default: 60%)\n"
            "• Whether 'Leave' is available in daily attendance and whether it counts as Present."
        ),
    },
    {
        "keywords": ["security", "csrf", "hash", "safe", "secure", "sql injection", "privacy", "protect"],
        "answer": (
            "Security & Privacy Features:\n"
            "• Passwords are securely hashed using Werkzeug.\n"
            "• All forms and API requests are protected with CSRF tokens (Flask-WTF).\n"
            "• Role-based access control enforces strict separation between Admin, Teacher, and Student routes.\n"
            "• SQLAlchemy ORM parameterizes all queries to prevent SQL injection, and session cookies use HttpOnly + SameSite=Lax."
        ),
    },
    {
        "keywords": ["tech", "technology", "stack", "database", "sqlite", "flask", "python", "bootstrap", "chart.js", "tables"],
        "answer": (
            "Technology Stack & Database:\n"
            "• Backend: Python, Flask, Flask-Login, SQLAlchemy, Pandas, OpenPyXL, ReportLab.\n"
            "• Database: SQLite (instance/attendance.db) with 13 relational tables (users, students, teachers, departments, courses, classes, academic_years, semesters, subjects, teacher_assignments, attendance_sessions, attendance_records, system_settings).\n"
            "• Frontend: HTML5, CSS3, JavaScript, Bootstrap 5, and Chart.js."
        ),
    },
    {
        "keywords": ["duplicate", "already exists", "prevent", "unique"],
        "answer": (
            "Duplicate Prevention:\n"
            "• Student IDs must be globally unique, and Roll Numbers must be unique within each class.\n"
            "• Attendance sessions are unique per (Class + Subject + Date) — if attendance is already recorded for that date, the system prompts you to Edit the existing session instead of creating a duplicate."
        ),
    },
]


def _match_website_kb(q: str) -> str | None:
    """Find the best matching website knowledge entry using keyword scoring."""
    best_score = 0
    best_answer = None
    for item in WEBSITE_KB:
        score = sum(2 if " " in kw and kw in q else (1 if kw in q else 0) for kw in item["keywords"])
        if score > best_score:
            best_score = score
            best_answer = item["answer"]
    return best_answer if best_score > 0 else None


def _lookup_student_details(raw: str, allowed_class_ids) -> str | None:
    """
    Search authorized students by Student ID, Roll Number, or Name mentioned in the query
    and return their full profile + live attendance details.
    """
    base_q = Student.query.filter(Student.is_active.is_(True))
    if allowed_class_ids is not None:
        if not allowed_class_ids:
            return None
        base_q = base_q.filter(Student.class_id.in_(allowed_class_ids))

    # 1. Exact token match for Student ID or Roll Number (e.g. STU2025001, CS01, EC02)
    tokens = re.findall(r"[A-Za-z0-9_-]{2,}", raw)
    matched_students = []
    for tok in tokens:
        if tok.lower() in {"student", "details", "about", "show", "tell", "me", "of", "for", "is", "the", "what", "attendance"}:
            continue
        hit = base_q.filter(
            db.or_(
                func.lower(Student.student_id) == tok.lower(),
                func.lower(Student.roll_number) == tok.lower(),
            )
        ).first()
        if hit:
            matched_students = [hit]
            break

    # 2. Name match against authorized students
    if not matched_students:
        q_lower = raw.lower()
        all_authorized = base_q.order_by(Student.full_name.asc()).all()
        # Full name substring match first
        exact_name_hits = [s for s in all_authorized if s.full_name.lower() in q_lower]
        if exact_name_hits:
            matched_students = exact_name_hits
        else:
            # Word-level name match (e.g. asking "Kabir" or "Mehta")
            stop_words = {
                "student", "details", "detail", "about", "show", "tell", "me", "of", "for",
                "is", "are", "the", "what", "whats", "attendance", "percentage", "profile",
                "info", "information", "check", "find", "get", "give", "how", "many", "class",
                "classes", "status", "eligible", "eligibility", "record", "records", "with",
            }
            name_tokens = [t.lower() for t in tokens if len(t) >= 3 and t.lower() not in stop_words]
            if name_tokens:
                matched_students = [
                    s for s in all_authorized
                    if any(nt in s.full_name.lower().split() for nt in name_tokens)
                ]

    if not matched_students:
        return None

    if len(matched_students) > 1:
        lines = []
        for s in matched_students[:5]:
            summ = get_student_attendance_summary(s.id)
            cls_name = f"{s.classroom.name} ({s.classroom.section})" if s.classroom else "Unassigned"
            lines.append(f"• {s.full_name} ({s.student_id} | Roll: {s.roll_number}) — {cls_name}: {summ['percentage']}% ({summ['status']})")
        return "I found multiple matching students:\n\n" + "\n".join(lines) + "\n\nAsk with the full name or Roll Number to see complete details."

    stu = matched_students[0]
    summ = get_student_attendance_summary(stu.id)
    breakdown = get_student_subject_breakdown(stu)

    cls_str = f"{stu.classroom.name} ({stu.classroom.section})" if stu.classroom else "Unassigned"
    course_str = stu.course.name if stu.course else "-"
    sem_str = stu.semester.name if stu.semester else "-"
    needed_str = (
        "Meets 75% requirement"
        if summ["classes_needed"] == 0
        else f"Needs +{summ['classes_needed']} consecutive classes for 75%"
    )

    subj_lines = []
    for item in breakdown:
        subj_lines.append(
            f"  - {item['subject'].code} ({item['subject'].name}): "
            f"{item['present_classes']}/{item['total_classes']} ({item['percentage']}%) [{item['status']}]"
        )
    subj_section = "\n".join(subj_lines) if subj_lines else "  - No subjects recorded"

    return (
        f"Student Details: {stu.full_name}\n"
        f"• Student ID: {stu.student_id} | Roll No: {stu.roll_number} | Gender: {stu.gender}\n"
        f"• Course: {course_str} | Class: {cls_str} | {sem_str}\n"
        f"• Email: {stu.email or '-'} | Mobile: {stu.mobile_number or '-'}\n\n"
        f"Attendance Summary:\n"
        f"• Conducted: {summ['total_classes']} | Present: {summ['present_classes']} | Absent: {summ['absent_classes']} | Leave: {summ['leave_classes']}\n"
        f"• Percentage: {summ['percentage']}% ({summ['status']}) — {needed_str}\n\n"
        f"Subject-wise Breakdown:\n{subj_section}"
    )


def answer_chat_query(message: str, user: User) -> Dict:
    """Process a user chat message using live DB queries, math helpers, and optional AI API."""
    raw = (message or "").strip()
    if not raw:
        return {"reply": "Please type a question so I can help you.", "source": "validation"}

    q = raw.lower()

    # 1. Percentage calculation with explicit numbers
    calc_reply = _try_percentage_calculation(raw)
    if calc_reply:
        return {"reply": calc_reply, "source": "calculator"}

    # Student-scoped assistant (never exposes other students' or institutional data)
    if user.is_student:
        stu = user.student_profile
        if not stu:
            return {"reply": "No student profile is linked to your account yet.", "source": "database"}
        summary = get_student_attendance_summary(stu.id)
        if "percentage" in q or "my attendance" in q or "eligible" in q or "75%" in q or "classes" in q or "dashboard" in q:
            needed_msg = (
                "You currently meet the 75% eligibility requirement."
                if summary["classes_needed"] == 0
                else f"You need to attend {summary['classes_needed']} additional consecutive classes to reach 75%."
            )
            return {
                "reply": (
                    f"Here is your personal attendance summary, {stu.full_name}:\n"
                    f"• Conducted Classes: {summary['total_classes']}\n"
                    f"• Present: {summary['present_classes']} | Absent: {summary['absent_classes']}\n"
                    f"• Attendance Percentage: {summary['percentage']}%\n"
                    f"• Status: {summary['status']}\n\n"
                    f"{needed_msg}"
                ),
                "source": "database",
            }
        kb_ans = _match_website_kb(q)
        if kb_ans:
            return {"reply": kb_ans, "source": "website_kb"}
        return {
            "reply": (
                f"Hi {stu.full_name}! Your current attendance is {summary['percentage']}% ({summary['status']}). "
                f"You can ask me 'What is my attendance percentage?', '40 out of 50', or any question about how this website works."
            ),
            "source": "student",
        }

    dash = get_dashboard_data(user)
    cards = dash["cards"]
    charts = dash["charts"]
    min_pct = dash["min_eligibility_percent"]
    allowed_class_ids = get_allowed_class_ids(user)

    # 1b. Student lookup by name, roll number, or student ID (role-scoped for Admin/Teacher)
    student_reply = _lookup_student_details(raw, allowed_class_ids)
    if student_reply:
        return {"reply": student_reply, "source": "student_lookup"}

    # 2. Explain specific chart or generic "Explain This Chart"
    if "explain this chart" in q or "present vs absent" in q:
        res = explain_chart("present_vs_absent", user)
        return {"reply": f"{res['title']}: {res['explanation']}\n\nNext step: {res['next_step']}", "source": "chart"}
    if "monthly" in q and "chart" in q or "overview chart" in q:
        res = explain_chart("monthly_overview", user)
        return {"reply": f"{res['title']}: {res['explanation']}\n\nNext step: {res['next_step']}", "source": "chart"}
    if "class-wise" in q or "class comparison" in q:
        res = explain_chart("class_comparison", user)
        return {"reply": f"{res['title']}: {res['explanation']}\n\nNext step: {res['next_step']}", "source": "chart"}
    if "distribution" in q and ("chart" in q or "percentage" in q):
        res = explain_chart("percentage_distribution", user)
        return {"reply": f"{res['title']}: {res['explanation']}\n\nNext step: {res['next_step']}", "source": "chart"}

    # 3. Dashboard overview
    if "explain my dashboard" in q or ("dashboard" in q and ("explain" in q or "summary" in q or "overview" in q)):
        reply = (
            f"Here is your live dashboard summary:\n"
            f"• Total Students: {cards['total_students']} | Teachers: {cards['total_teachers']} | Classes: {cards['total_classes']} | Subjects: {cards['total_subjects']}\n"
            f"• Today's Attendance: {cards['today_present']} Present, {cards['today_absent']} Absent\n"
            f"• Alerts: {cards['below_75_count']} students are currently below {int(min_pct)}% attendance.\n\n"
            f"Click 'Explain This Chart' next to any dashboard chart for a detailed breakdown."
        )
        return {"reply": reply, "source": "database"}

    # 4. Today's present / absent
    if "present today" in q or ("how many" in q and "present" in q and "today" in q):
        return {
            "reply": f"According to today's finalized attendance records, {cards['today_present']} students are marked Present today (and {cards['today_absent']} are Absent).",
            "source": "database",
        }
    if "absent today" in q or ("how many" in q and "absent" in q and "today" in q):
        return {
            "reply": f"According to today's finalized attendance records, {cards['today_absent']} students are marked Absent today (and {cards['today_present']} are Present).",
            "source": "database",
        }

    # 5. Low attendance / below 75%
    if "below 75" in q or "low attendance" in q or "ineligible" in q or "find low attendance" in q:
        below = get_bulk_students_attendance(only_below_threshold=True, allowed_class_ids=allowed_class_ids)
        below.sort(key=lambda x: x["percentage"])
        if not below:
            return {
                "reply": f"Great news! According to current database records, 0 authorized students are below {int(min_pct)}% attendance.",
                "source": "database",
            }
        top_lines = "\n".join(
            f"• {r['student'].full_name} ({r['student'].roll_number}): {r['percentage']}% — needs +{r['classes_needed']} consecutive classes"
            for r in below[:5]
        )
        more = f"\n...and {len(below) - 5} more." if len(below) > 5 else ""
        return {
            "reply": (
                f"According to current database records, {len(below)} student(s) have attendance below {int(min_pct)}%:\n\n"
                f"{top_lines}{more}\n\nOpen the Low Attendance page to view all details or export a report."
            ),
            "source": "database",
        }

    # 6. Highest / lowest class
    if "highest" in q and "class" in q or "lowest" in q and "class" in q:
        labels = charts["class_labels"]
        pcts = charts["class_percentages"]
        if not labels:
            return {"reply": "No authorized classes have attendance data yet.", "source": "database"}
        pairs = list(zip(labels, pcts))
        hi = max(pairs, key=lambda x: x[1])
        lo = min(pairs, key=lambda x: x[1])
        return {
            "reply": f"Across your authorized classes, {hi[0]} has the highest average attendance at {hi[1]}%, and {lo[0]} has the lowest at {lo[1]}%.",
            "source": "database",
        }

    # 7. Lowest attendance subject
    if "subject" in q and ("lowest" in q or "highest" in q):
        sess_q = AttendanceSession.query.filter(
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
        if allowed_class_ids is not None:
            sess_q = sess_q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else sess_q.filter(False)
        sessions = sess_q.all()
        subj_stats: Dict[str, List[int]] = {}
        for s in sessions:
            key = f"{s.subject.code} - {s.subject.name}"
            if key not in subj_stats:
                subj_stats[key] = [0, 0]
            subj_stats[key][0] += sum(1 for r in s.records if r.status == "Present")
            subj_stats[key][1] += len(s.records)
        rates = [(k, round((v[0] / v[1]) * 100, 1)) for k, v in subj_stats.items() if v[1] > 0]
        if not rates:
            return {"reply": "No finalized subject attendance sessions are available yet.", "source": "database"}
        hi = max(rates, key=lambda x: x[1])
        lo = min(rates, key=lambda x: x[1])
        return {
            "reply": f"Among recorded subjects, {lo[0]} has the lowest attendance rate at {lo[1]}%, while {hi[0]} has the highest at {hi[1]}%.",
            "source": "database",
        }

    # 8. Formula / 75% rule / Calculate Attendance prompt
    if "calculate attendance" in q or ("how" in q and "calculated" in q) or "what is attendance percentage" in q or "check 75%" in q:
        return {
            "reply": (
                f"Attendance Percentage Formula:\n"
                f"Attendance % = (Total Present Classes / Total Conducted Classes) × 100\n\n"
                f"Eligibility Rules:\n"
                f"• {int(min_pct)}% or above: Eligible\n"
                f"• 60% to {int(min_pct) - 0.1}%: Low Attendance\n"
                f"• Below 60%: Critical Attendance\n\n"
                f"Tip: You can ask me '40 out of 50' anytime and I will calculate the percentage and exact classes needed to reach {int(min_pct)}%!"
            ),
            "source": "formula",
        }

    # 9. Application guide & Website Knowledge Base
    guide = _guide_response(q)
    if guide:
        return {"reply": guide, "source": "guide"}

    kb_ans = _match_website_kb(q)
    if kb_ans:
        return {"reply": kb_ans, "source": "website_kb"}

    # 10. Optional external AI fallback with minimum necessary verified context
    ai_context = {
        "role": user.role,
        "summary_cards": cards,
        "class_comparison": dict(zip(charts["class_labels"], charts["class_percentages"])),
        "min_eligibility_percent": min_pct,
    }
    ai_reply = generate_ai_response(
        "You are SmartAttend AI, the assistant for Smart Attendance & Percentage Checker. "
        "Answer concisely and accurately using ONLY the verified database context. Never invent student records or numbers.",
        raw,
        ai_context,
    )
    if ai_reply:
        return {"reply": ai_reply, "source": "ai"}

    # 11. Graceful fallback
    return {
        "reply": (
            f"I'm SmartAttend AI. Based on your current records: you have {cards['total_students']} students, "
            f"{cards['today_present']} present today, and {cards['below_75_count']} below {int(min_pct)}%.\n\n"
            f"Try asking:\n"
            f"• 'How many students are below 75%?'\n"
            f"• '40 out of 50'\n"
            f"• 'Which class has the highest attendance?'\n"
            f"• 'How to mark attendance?'"
        ),
        "source": "fallback",
    }
