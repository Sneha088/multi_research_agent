from utils.arxiv_client import search_arxiv
from utils.semantic_scholar import search_semantic_scholar
from utils.helpers import print_info, print_divider, print_warning


def compute_score(paper, keywords):
    """Basic relevance scoring."""
    title = paper.get("title", "").lower()
    abstract = paper.get("abstract", "").lower()

    score = 0
    for kw in keywords:
        kw_lower = kw.lower()
        if kw_lower in title:
            score += 3
        if kw_lower in abstract:
            score += 1
            
        # Give points for partial word matches to avoid 0 score
        for word in kw_lower.split():
            if len(word) > 3:
                if word in title:
                    score += 0.5
                if word in abstract:
                    score += 0.25

    return score


def normalize_title(title):
    """Normalize title for better deduplication."""
    return "".join(c for c in title.lower() if c.isalnum() or c.isspace()).strip()


def safe_year(year):
    """Convert year safely to int."""
    try:
        return int(year)
    except:
        return 0


def is_valid_paper(paper):
    """Filter low-quality papers safely."""
    if not paper.get("abstract"):
        return False

    if len(paper["abstract"]) < 50:
        return False

    year = safe_year(paper.get("year"))

    if year != 0 and year < 2015:
        return False

    return True


def safe_search(func, keyword, max_results):
    """Wrapper to prevent crashes."""
    try:
        return func(keyword, max_results=max_results)
    except Exception as e:
        print_warning(f"{func.__name__} failed for '{keyword}': {e}")
        return []


def run_search(plan: dict, max_per_keyword: int = 2, max_total: int = 10) -> list[dict]:
    keywords = plan.get("keywords", [])
    if not keywords:
        print_warning("No keywords found in plan.")
        return []

    all_papers = []
    seen_titles = set()

    for kw in keywords:
        print_info("Searching", f'"{kw}"')

        arxiv_results = safe_search(search_arxiv, kw, max_per_keyword)
        ss_results = safe_search(search_semantic_scholar, kw, max_per_keyword)

        for paper in arxiv_results + ss_results:
            # Step 1: Basic validation
            if not is_valid_paper(paper):
                continue

            # Step 2: Compute relevance score
            paper["score"] = compute_score(paper, keywords)

            # 🔥 Step 3: FILTER LOW-QUALITY PAPERS
            # Lowered threshold to avoid discarding relevant results from API search
            if paper["score"] < 1.0:
                continue

            # Step 4: Deduplication
            title_key = normalize_title(paper.get("title", ""))

            if title_key in seen_titles:
                continue

            seen_titles.add(title_key)
            all_papers.append(paper)

    if not all_papers:
        print_warning("No valid papers found after filtering.")
        return []

    # Step 5: Sort by relevance score
    all_papers.sort(key=lambda x: x.get("score", 0), reverse=True)

    final_papers = all_papers[:max_total]

    print_divider()
    print_info("Total Papers Found", f"{len(final_papers)} (ranked & filtered)")

    for i, p in enumerate(final_papers, 1):
        authors_str = ", ".join(p.get("authors", [])) or "Unknown"
        print(f"    [{i:02d}] [{p.get('source', '?')}] {p['title'][:70]} ({p.get('year', 'N/A')}) | Score: {p.get('score', 0)}")

    return final_papers