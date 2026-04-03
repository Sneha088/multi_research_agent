import json
from utils.llm import call_llm
from utils.helpers import print_info

SYSTEM_PROMPT = """You are a research planning expert. 
Decompose queries into structured sub-topics and high-quality academic search keywords.
Return ONLY valid JSON. No explanations, no markdown."""

MAX_RETRIES = 2


def clean_keywords(keywords):
    """Normalize and deduplicate keywords."""
    seen = set()
    cleaned = []

    for kw in keywords:
        kw = kw.strip().lower()
        if kw and kw not in seen:
            seen.add(kw)
            cleaned.append(kw)

    return cleaned


def validate_plan(plan):
    """Ensure plan structure is usable."""
    if not isinstance(plan, dict):
        return False

    if "sub_topics" not in plan or "keywords" not in plan:
        return False

    if not isinstance(plan["sub_topics"], list) or not isinstance(plan["keywords"], list):
        return False

    if len(plan["keywords"]) == 0:
        return False

    return True


def fallback_plan(query: str):
    """Smarter fallback instead of garbage."""
    return {
        "sub_topics": [
            f"Overview of {query}",
            f"Key methods in {query}",
            f"Applications of {query}",
            f"Challenges in {query}"
        ],
        "keywords": [
            query,
            f"{query} research paper",
            f"{query} survey",
            f"{query} review",
            f"{query} recent advances"
        ]
    }


def run_planner(query: str) -> dict:
    prompt = f"""Given this research query: "{query}"

Decompose into:
1. "sub_topics": 4-5 focused research sub-topics
2. "keywords": 6-8 high-quality academic search phrases

Return ONLY JSON:
{{
  "sub_topics": [...],
  "keywords": [...]
}}"""

    plan = None

    for attempt in range(MAX_RETRIES):
        response = call_llm(prompt, system_prompt=SYSTEM_PROMPT, temperature=0.4)

        cleaned = response.strip()

        # Remove markdown fences if present
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1])

        try:
            plan = json.loads(cleaned)

            if validate_plan(plan):
                break

        except json.JSONDecodeError:
            pass

    # If still invalid → fallback
    if not validate_plan(plan):
        plan = fallback_plan(query)

    # Clean keywords
    plan["keywords"] = clean_keywords(plan["keywords"])

    # Limit size (control explosion)
    plan["sub_topics"] = plan["sub_topics"][:5]
    plan["keywords"] = plan["keywords"][:8]

    # Print output
    print_info("Sub-Topics", f"{len(plan['sub_topics'])} identified")
    for i, t in enumerate(plan["sub_topics"], 1):
        print(f"    {i}. {t}")

    print_info("Search Keywords", f"{len(plan['keywords'])} phrases")
    for kw in plan["keywords"]:
        print(f"    • {kw}")

    return plan