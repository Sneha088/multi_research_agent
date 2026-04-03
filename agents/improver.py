from utils.llm import call_llm
from utils.helpers import print_info, truncate
from agents.report import build_paper_context

SYSTEM_PROMPT = """You are an expert academic writer. Improve research reports using reviewer feedback. Maintain markdown structure and citations."""

MAX_RETRIES = 1


def validate_improvement(original: str, improved: str) -> bool:
    if not improved or len(improved) < 200:
        return False
    if len(improved) < 0.6 * len(original):
        return False
    return "## Executive Summary" in improved and "## References" in improved


def run_improver(report: str, feedback: dict, papers: list[dict], original_query: str) -> str:
    weaknesses = "; ".join(feedback.get("weaknesses", []))[:300]
    suggestions = "; ".join(feedback.get("suggestions", []))[:300]
    score = feedback.get("score", 5)

    # Use a short snippet to keep tokens low
    report_snippet = truncate(report, max_chars=1500)

    prompt = f"""Improve this research report on "{original_query}" (current score: {score}/10).

Issues: {weaknesses}
Fix suggestions: {suggestions}

Report to improve:
{report_snippet}

Return ONLY the improved full report keeping all sections (## Executive Summary, ## Sub-Topic Analyses, ## Key Findings Across Literature, ## Limitations & Future Research Directions, ## References). Keep citations like [1],[2]."""

    for _ in range(MAX_RETRIES):
        try:
            response = call_llm(prompt, system_prompt=SYSTEM_PROMPT, temperature=0.3, max_tokens=1200)
            if validate_improvement(report, response):
                print_info("Improved Report Length", f"{len(response)} characters")
                return response
        except Exception:
            break

    # Fallback: return original unchanged
    print_info("Improver", "Using original report (improvement skipped)")
    return report