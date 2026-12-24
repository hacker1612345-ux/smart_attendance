from typing import Dict
from models import User
from services.ai_service import generate_ai_response
from services.attendance_service import get_dashboard_data


CHART_METADATA = {
    "monthly_overview": {
        "title": "Monthly Attendance Overview",
        "description": "Tracks Present and Absent student counts across recent recorded attendance sessions.",
    },
    "present_vs_absent": {
        "title": "Present vs Absent Statistics",
        "description": "Shows the overall distribution of Present, Absent, and Leave attendance records.",
    },
    "class_comparison": {
        "title": "Class-wise Attendance Comparison",
        "description": "Compares average attendance percentages across your authorized classes.",
    },
    "percentage_distribution": {
        "title": "Attendance Percentage Distribution",
        "description": "Groups students into Critical (<60%), Low (60-74%), Good (75-89%), and Excellent (90-100%) ranges.",
    },
}


def explain_chart(chart_id: str, user: User) -> Dict:
    """Retrieve live chart data for the user's role and generate a data-grounded explanation."""
    if chart_id not in CHART_METADATA:
        return {
            "title": "Unknown Chart",
            "explanation": "I could not find that chart. Please choose one of the dashboard charts.",
            "highlights": [],
            "next_step": "Open the Dashboard to inspect all available charts.",
        }

    data = get_dashboard_data(user)
    charts = data["charts"]
    min_pct = data["min_eligibility_percent"]
    meta = CHART_METADATA[chart_id]
    highlights = []
    next_step = ""
    context = {}

    if chart_id == "monthly_overview":
        labels = charts["trend_labels"]
        present = charts["trend_present"]
        absent = charts["trend_absent"]
        context = {"labels": labels, "present": present, "absent": absent}

        if not labels:
            explanation = "There are no finalized attendance sessions recorded yet for the Monthly Attendance Overview."
            next_step = "Mark daily attendance under Attendance -> Mark Attendance to populate this trend."
        else:
            total_p = sum(present)
            total_a = sum(absent)
            latest_label = labels[-1]
            latest_p, latest_a = present[-1], absent[-1]
            latest_tot = latest_p + latest_a
            latest_rate = round((latest_p / latest_tot) * 100, 1) if latest_tot > 0 else 0.0

            trend_note = ""
            if len(labels) >= 2:
                prev_tot = present[-2] + absent[-2]
                prev_rate = round((present[-2] / prev_tot) * 100, 1) if prev_tot > 0 else 0.0
                diff = round(latest_rate - prev_rate, 1)
                if diff > 0:
                    trend_note = f"Attendance improved by +{diff}% on {latest_label} ({latest_rate}%) compared to {labels[-2]} ({prev_rate}%)."
                elif diff < 0:
                    trend_note = f"Attendance decreased by {abs(diff)}% on {latest_label} ({latest_rate}%) compared to {labels[-2]} ({prev_rate}%)."
                else:
                    trend_note = f"Attendance remained steady at {latest_rate}% between {labels[-2]} and {latest_label}."

            explanation = (
                f"This chart shows Present vs Absent counts across the last {len(labels)} recorded session dates. "
                f"Across these sessions, there were {total_p} Present and {total_a} Absent records. {trend_note}"
            )
            highlights = [
                f"Latest date ({latest_label}): {latest_p} Present, {latest_a} Absent ({latest_rate}%)",
                f"Total Present across window: {total_p}",
                f"Total Absent across window: {total_a}",
            ]
            next_step = "Review Class-wise Attendance Comparison or Attendance History to see which classes drove the change."

    elif chart_id == "present_vs_absent":
        p = charts["overall_present"]
        a = charts["overall_absent"]
        l = charts["overall_leave"]
        tot = p + a + l
        context = {"present": p, "absent": a, "leave": l, "total": tot}

        if tot == 0:
            explanation = "No finalized attendance records exist yet to calculate Present vs Absent statistics."
            next_step = "Mark and finalize an attendance session to view overall statistics."
        else:
            p_pct = round((p / tot) * 100, 1)
            a_pct = round((a / tot) * 100, 1)
            diff = p - a
            explanation = (
                f"This chart compares all finalized attendance records: {p} Present ({p_pct}%), "
                f"{a} Absent ({a_pct}%), and {l} Leave out of {tot} total records. "
                f"Present records exceed Absent records by {diff}."
            )
            highlights = [
                f"Present: {p} ({p_pct}%)",
                f"Absent: {a} ({a_pct}%)",
                f"Leave: {l}",
            ]
            next_step = "Check the Low Attendance page if the absent rate is pushing any students below 75%."

    elif chart_id == "class_comparison":
        labels = charts["class_labels"]
        pcts = charts["class_percentages"]
        context = {"classes": dict(zip(labels, pcts))}

        if not labels:
            explanation = "No classes are available in your authorized scope to compare."
            next_step = "Create classes under Courses & Classes or ask an administrator for class assignments."
        else:
            pairs = list(zip(labels, pcts))
            highest = max(pairs, key=lambda x: x[1])
            lowest = min(pairs, key=lambda x: x[1])
            explanation = (
                f"This chart compares average attendance across {len(labels)} authorized classes. "
                f"{highest[0]} has the highest average attendance at {highest[1]}%, "
                f"while {lowest[0]} has the lowest at {lowest[1]}%."
            )
            highlights = [
                f"Highest: {highest[0]} ({highest[1]}%)",
                f"Lowest: {lowest[0]} ({lowest[1]}%)",
            ]
            next_step = f"Open Percentage Checker filtered by {lowest[0]} to identify students needing support."

    else:  # percentage_distribution
        labels = charts["dist_labels"]
        vals = charts["dist_values"]
        context = {"distribution": dict(zip(labels, vals)), "min_eligibility_percent": min_pct}
        total_stu = sum(vals)

        if total_stu == 0:
            explanation = "No students have finalized attendance sessions yet for percentage distribution."
            next_step = "Record attendance sessions to classify students into eligibility ranges."
        else:
            crit = vals[0] if len(vals) > 0 else 0
            low = vals[1] if len(vals) > 1 else 0
            below = crit + low
            eligible = total_stu - below
            explanation = (
                f"Out of {total_stu} students with recorded sessions, {eligible} are Eligible (≥{int(min_pct)}%) "
                f"and {below} are below {int(min_pct)}% ({low} Low Attendance at 60–74%, and {crit} Critical below 60%)."
            )
            highlights = [
                f"Eligible (≥{int(min_pct)}%): {eligible} students",
                f"Low Attendance (60–74%): {low} students",
                f"Critical (<60%): {crit} students",
            ]
            next_step = "Open Low Attendance Alerts to view the exact consecutive classes each below-75% student needs."

    # Optional AI phrasing if an external AI provider key is configured
    ai_text = generate_ai_response(
        "You are SmartAttend AI. Explain the provided dashboard chart clearly in 2-3 sentences using ONLY the verified context.",
        f"Explain the '{meta['title']}' chart.",
        context,
    )
    if ai_text:
        explanation = ai_text

    return {
        "chart_id": chart_id,
        "title": meta["title"],
        "explanation": explanation,
        "highlights": highlights,
        "next_step": next_step,
    }
