"""The downloadable PDF report for a resume analysis."""
import io
from html import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.models import Analysis

METHOD_NOTES = {
    "rule_based": "The scores, checks and tips below come from rule-based checks of the resume text, not from AI.",
    "simulated": "These scores are placeholders from an earlier version and do not reflect the resume. "
                 "Upload it again for a real analysis.",
}


def build_report(analysis: Analysis) -> bytes:
    styles = getSampleStyleSheet()
    body = ParagraphStyle("Body", parent=styles["Normal"], leading=15, spaceAfter=4)
    note = ParagraphStyle("Note", parent=body, textColor=HexColor("#5b6472"))
    story = [Paragraph(escape(f"Interview Prep Report: {analysis.role}"), styles["Title"])]

    def section(title: str, lines: list[str]) -> None:
        if lines:
            story.append(Spacer(1, 8))
            story.append(Paragraph(escape(title), styles["Heading2"]))
            story.extend(Paragraph(escape(line), body) for line in lines)

    date = f"{analysis.created_at:%d %B %Y}" if analysis.created_at else "Unknown date"
    story.append(Paragraph(escape(f"{analysis.filename}, {date}"), note))
    story.append(Paragraph(escape(METHOD_NOTES.get(analysis.method, "")), note))

    section("Scores", [
        f"Overall: {analysis.overall_score or 0:.0f}%",
        f"ATS readiness: {analysis.ats_score or 0:.0f}%",
        f"Keyword match: {analysis.keyword_match or 0:.0f}%",
        f"Structure: {analysis.formatting_score or 0:.0f}%",
    ])
    section("Checks", [f"{'Pass' if c['passed'] else 'Fix'}: {c['label']} ({c['detail']})" for c in analysis.checks or []])
    section("Skills", [
        f"{s['name']}: {s['mentions']} mention{'s' * (s['mentions'] != 1)}" if "mentions" in s
        else f"{s['name']}: {s['user']}% (required {s['required']}%)"
        for s in analysis.skills or []
    ])
    section("Resume tips", [f"• {t}" for t in analysis.tips or []])
    ai = analysis.ai_result
    if ai:
        section(f"AI assessment by {ai['model']}", [
            ai["summary"], f"Role match: {ai['role_match_score']}%", f"Technical skills: {ai['skills_score']}%",
            f"Relevant experience: {ai['experience_score']}%", f"Focus on this role: {ai['relevance_score']}%",
            "This is a language model's opinion. It can be wrong."])
        section("AI: skills not shown", [f"• {s['name']} ({s['importance']}): {s['reason']}" for s in ai["missing_skills"]])
        section("AI: suggested improvements", [f"• {i['issue']} {i['suggestion']}" for i in ai["improvements"]])
    section("Technical questions", [f"{i}. {q}" for i, q in enumerate(analysis.technical_questions or [], 1)])
    section("HR questions", [f"{i}. {q}" for i, q in enumerate(analysis.hr_questions or [], 1)])
    section("7-day preparation plan", [f"Day {d['day']}: {d['focus']}. {d['tasks']}." for d in analysis.plan or []])

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=f"Interview Prep Report: {analysis.role}").build(story)
    return buffer.getvalue()
