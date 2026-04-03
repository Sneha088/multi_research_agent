"""
CriticAgent — fast heuristic scoring.
Evaluates the report structure and content without LLM calls.
Falls back to LLM only if the report is severely malformed.
"""
import re
from utils.helpers import print_info, truncate


REQUIRED_SECTIONS = [
    "## Executive Summary",
    "## Sub-Topic Analyses",
    "## Key Findings",
    "## References"
]


def heuristic_score(report: str, query: str) -> dict:
    """Score the report based on structure, length, citations and query coverage."""
    score = 5  # base score

    # +1 for each required section present
    for section in REQUIRED_SECTIONS:
        if section.lower() in report.lower():
            score += 0.5

    # +1 if report is long enough (>800 chars)
    if len(report) > 800:
        score += 0.5
    if len(report) > 2000:
        score += 0.5

    # +1 if citations like [1], [2] are present
    citations = re.findall(r'\[\d+\]', report)
    if len(citations) >= 2:
        score += 0.5
    if len(citations) >= 5:
        score += 0.5

    # +1 if query keywords appear in the report
    query_words = [w for w in query.lower().split() if len(w) > 3]
    hit_count = sum(1 for w in query_words if w in report.lower())
    if hit_count >= len(query_words) * 0.5:
        score += 1

    score = max(1, min(int(score), 9))

    # Build feedback
    strengths = []
    weaknesses = []
    suggestions = []

    if len(report) > 1500:
        strengths.append("Report has good length and depth.")
    else:
        weaknesses.append("Report could be more detailed.")
        suggestions.append("Expand each section with more analysis.")

    if citations:
        strengths.append(f"Contains {len(citations)} inline citations.")
    else:
        weaknesses.append("No inline citations found.")
        suggestions.append("Add [1], [2] style citations from the references.")

    present = [s for s in REQUIRED_SECTIONS if s.lower() in report.lower()]
    missing = [s for s in REQUIRED_SECTIONS if s.lower() not in report.lower()]

    if present:
        strengths.append(f"Includes {len(present)} required sections.")
    if missing:
        weaknesses.append(f"Missing sections: {', '.join(missing)}")
        suggestions.append("Ensure all required sections are present.")

    if hit_count >= len(query_words) * 0.5:
        strengths.append("Report addresses the query topic well.")
    else:
        weaknesses.append("Report may not fully address the query.")
        suggestions.append("Include more content directly related to the query.")

    return {
        "score": score,
        "strengths": strengths or ["Report generated successfully."],
        "weaknesses": weaknesses or ["Minor improvements possible."],
        "suggestions": suggestions or ["Continue refining for higher quality."]
    }


def run_critic(report: str, original_query: str) -> dict:
    """Fast heuristic critic — no LLM calls, instant results."""
    feedback = heuristic_score(report, original_query)

    score = feedback["score"]
    score_color = "🟢" if score >= 7 else ("🟡" if score >= 5 else "🔴")

    print_info("Quality Score", f"{score_color} {score}/10 (heuristic)")
    print_info("Strengths", str(len(feedback["strengths"])))
    for s in feedback["strengths"]:
        print(f"    ✓ {s}")
    print_info("Weaknesses", str(len(feedback["weaknesses"])))
    for w in feedback["weaknesses"]:
        print(f"    ✗ {w}")

    return feedback