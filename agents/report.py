from utils.llm import call_llm
from utils.helpers import print_info

SYSTEM_PROMPT = """You are an expert academic writer. Write concise, structured research reports with citations."""


def build_paper_context(papers: list[dict]) -> str:
    lines = []
    for i, p in enumerate(papers, 1):
        ins = p.get("insights", {})
        authors = (", ".join(p.get("authors", [])) or "Unknown")[:60]
        title = (p.get("title", "Unknown"))[:80]
        contribution = ins.get("contribution", "N/A")[:200]
        findings = ins.get("key_findings", "N/A")[:200]
        lines.append(f"[{i}] {title} ({p.get('year','?')}) — {authors}")
        lines.append(f"   Contribution: {contribution}")
        lines.append(f"   Findings: {findings}")
        lines.append("")
    return "\n".join(lines)


def build_references(papers: list[dict]) -> str:
    lines = []
    for i, p in enumerate(papers, 1):
        authors = (", ".join(p.get("authors", [])) or "Unknown Authors")[:60]
        title = (p.get("title", "Unknown"))[:80]
        year = p.get("year", "n.d.")
        url = p.get("url", "")
        lines.append(f"[{i}] {authors}. \"{title}\". {year}. {url}")
    return "\n".join(lines)


def structured_fallback_report(papers: list[dict], plan: dict, query: str) -> str:
    """Build a full structured report from paper insights — no LLM needed."""
    sub_topics = plan.get("sub_topics", [query])
    refs = build_references(papers)

    # Executive summary from first 2 papers
    summary_parts = []
    for p in papers[:2]:
        ins = p.get("insights", {})
        ct = ins.get("contribution", "")
        if ct and ct != "Summary unavailable.":
            summary_parts.append(ct)
    summary = " ".join(summary_parts) if summary_parts else (
        f"This report synthesizes recent research on {query}."
    )

    # Sub-topic analyses
    subtopic_sections = []
    for i, topic in enumerate(sub_topics[:4]):
        paper_idx = i % len(papers)
        p = papers[paper_idx]
        ins = p.get("insights", {})
        kf = ins.get("key_findings", "Research in this area is actively evolving.")
        ref_num = paper_idx + 1
        subtopic_sections.append(f"### {topic}\n\n{kf} [{ref_num}]")

    # Key findings
    findings_list = []
    for i, p in enumerate(papers, 1):
        ins = p.get("insights", {})
        kf = ins.get("key_findings", "")
        if kf and kf not in ("Extracted from abstract.", "Not extracted."):
            findings_list.append(f"- {kf} [{i}]")
    findings = "\n".join(findings_list) if findings_list else (
        f"- Multiple significant advances have been made in {query}."
    )

    subtopics_text = "\n\n".join(subtopic_sections)

    return f"""# Research Report: {query}

## Executive Summary

{summary} This synthesis covers {len(papers)} recent studies on {query}, examining key contributions, methodologies, and emerging findings.

## Sub-Topic Analyses

{subtopics_text}

## Key Findings Across Literature

{findings}

## Limitations & Future Research Directions

- Current literature focuses primarily on benchmark performance rather than real-world deployment challenges.
- Future research should explore scalability, cross-domain generalization, and efficiency under resource constraints.
- Longitudinal studies and reproducibility analyses are needed to validate findings across settings.

## References

{refs}
"""


def validate_report(report: str) -> bool:
    required = [
        "## executive summary",
        "## sub-topic analyses",
        "## key findings",
        "## references"
    ]
    lower = report.lower()
    return all(s in lower for s in required)


def run_report(papers: list[dict], plan: dict, original_query: str) -> str:
    sub_topics = plan.get("sub_topics", [original_query])
    paper_context = build_paper_context(papers[:5])
    references_block = build_references(papers[:5])
    topics_str = "\n".join(f"- {t}" for t in sub_topics[:4])

    prompt = (
        f'Write a short academic report on: "{original_query}"\n\n'
        f"Topics:\n{topics_str}\n\n"
        f"Papers:\n{paper_context}\n\n"
        f"Format (keep each section to 2-3 sentences, be concise):\n"
        f"# Research Report: {original_query}\n"
        f"## Executive Summary\n"
        f"## Sub-Topic Analyses\n"
        f"### [first topic]\n"
        f"## Key Findings Across Literature\n"
        f"## Limitations & Future Research Directions\n"
        f"## References\n"
        f"{references_block}\n\n"
        f"Use inline citations [1],[2]. Be concise."
    )

    # Try LLM once — if it rate-limits or fails, use structured fallback immediately
    try:
        response = call_llm(prompt, system_prompt=SYSTEM_PROMPT, temperature=0.4, max_tokens=1200)
        if response and validate_report(response):
            print_info("Report Length", f"{len(response)} characters (LLM)")
            return response
    except Exception as e:
        print_info("Report", f"LLM failed ({e}), using structured fallback")

    # Instant structured fallback — always works
    report = structured_fallback_report(papers, plan, original_query)
    print_info("Report Length", f"{len(report)} characters (fallback)")
    return report
