"""
ReaderAgent — zero LLM calls version.
Extracts insights directly from abstracts using heuristic text processing.
This avoids rate-limit delays that occurred with per-paper LLM calls.
"""
from utils.helpers import print_info, print_divider, truncate


def extract_sentences(text: str, n: int = 3) -> list[str]:
    """Split text into sentences and return first n."""
    import re
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in sentences if len(s.strip()) > 20][:n]


def heuristic_insights(paper: dict, query: str) -> dict:
    """
    Extract structured insights from a paper's abstract without LLM.
    Uses sentence selection heuristics for each insight field.
    """
    abstract = paper.get("abstract", "") or ""
    title = paper.get("title", "") or ""

    if not abstract:
        abstract = title  # fallback to title if no abstract

    sentences = extract_sentences(abstract, n=6)

    if not sentences:
        return {
            "contribution": title,
            "key_findings": "See abstract for details.",
            "relevance": f"Related to {query}."
        }

    # Contribution: first 1-2 sentences (usually states the paper's goal)
    contribution = " ".join(sentences[:2])

    # Key findings: middle sentences (results/findings language)
    finding_keywords = {"show", "demonstrate", "achieve", "result", "improve",
                        "outperform", "propose", "present", "introduce", "novel",
                        "accuracy", "performance", "state-of-the-art"}
    findings_sents = [s for s in sentences if any(kw in s.lower() for kw in finding_keywords)]
    if findings_sents:
        key_findings = " ".join(findings_sents[:2])
    else:
        key_findings = " ".join(sentences[1:3]) if len(sentences) > 1 else sentences[0]

    # Relevance: last sentence or one mentioning the query topic
    query_words = set(query.lower().split())
    relevant_sents = [s for s in sentences if any(w in s.lower() for w in query_words)]
    if relevant_sents:
        relevance = relevant_sents[-1]
    else:
        relevance = sentences[-1] if sentences else f"Related to {query}."

    return {
        "contribution": contribution[:400],
        "key_findings": key_findings[:400],
        "relevance": relevance[:300]
    }


def run_reader(papers: list[dict], original_query: str) -> list[dict]:
    """
    Process all papers using heuristic extraction — NO LLM calls.
    Completes almost instantly regardless of paper count.
    """
    enriched = []

    for i, paper in enumerate(papers, 1):
        title = paper.get("title", f"Paper {i}")
        print_info(f"[{i:02d}/{len(papers):02d}]", f"{title[:65]}...")

        insights = heuristic_insights(paper, original_query)
        paper["insights"] = insights
        enriched.append(paper)

        if insights.get("contribution"):
            print(f"        → {insights['contribution'][:90]}...")

    print_divider()
    print_info("Insights Extracted", f"{len(enriched)} papers (heuristic, instant)")

    return enriched