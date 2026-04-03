import requests
import time
from utils.helpers import clean_text

SS_API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
SS_HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

MAX_RETRIES = 2
REQUEST_DELAY = 1


def is_valid_paper(title, abstract):
    if not title or not abstract:
        return False
    if len(abstract) < 50:
        return False
    return True


def safe_authors(authors_list):
    try:
        return [a.get("name", "") for a in authors_list][:3]
    except:
        return []


def search_semantic_scholar(query: str, max_results: int = 5) -> list[dict]:
    params = {
        "query": query,
        "limit": max_results,
        "fields": "title,authors,abstract,year,externalIds,url",
    }

    response = None

    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(
                SS_API_URL,
                params=params,
                headers=SS_HEADERS,
                timeout=15
            )
            response.raise_for_status()
            break
        except requests.RequestException as e:
            wait = 2 ** attempt
            print(f"[Semantic Scholar] Request failed (attempt {attempt+1}). Retrying in {wait}s...")
            time.sleep(wait)

    if not response:
        return []

    try:
        data = response.json()
    except Exception:
        return []

    papers = []

    for item in data.get("data", []):
        try:
            title = clean_text(item.get("title", ""))
            abstract = clean_text(item.get("abstract") or "")
            year = str(item.get("year") or "N/A")

            ext_ids = item.get("externalIds") or {}
            arxiv_id = ext_ids.get("ArXiv")
            ss_url = item.get("url") or ""
            url = f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ss_url

            authors = safe_authors(item.get("authors") or [])

            if not is_valid_paper(title, abstract):
                continue

            papers.append({
                "title": title,
                "authors": authors,
                "abstract": abstract,
                "url": url,
                "year": year,
                "source": "Semantic Scholar",
            })

        except Exception:
            continue  # skip bad entries safely

    # Politeness delay
    time.sleep(REQUEST_DELAY)

    return papers