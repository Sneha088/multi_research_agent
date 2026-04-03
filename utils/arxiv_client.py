import requests
import time
import xml.etree.ElementTree as ET
from utils.helpers import clean_text

ARXIV_API_URL = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom"}

MAX_RETRIES = 2
REQUEST_DELAY = 1  # polite delay


def safe_year(published_text):
    try:
        return published_text[:4]
    except:
        return "N/A"


def search_arxiv(query: str, max_results: int = 5) -> list[dict]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    response = None

    for attempt in range(MAX_RETRIES):
        try:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            response = requests.get(ARXIV_API_URL, params=params, headers=headers, timeout=15)
            response.raise_for_status()
            break
        except requests.RequestException as e:
            wait = 2 ** attempt
            print(f"[arXiv] Request failed (attempt {attempt+1}). Retrying in {wait}s...")
            time.sleep(wait)

    if not response:
        return []

    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as e:
        print(f"[arXiv] XML parse error: {e}")
        return []

    papers = []

    for entry in root.findall("atom:entry", NS):
        try:
            title_el = entry.find("atom:title", NS)
            abstract_el = entry.find("atom:summary", NS)
            url_el = entry.find("atom:id", NS)
            published_el = entry.find("atom:published", NS)

            title = clean_text(title_el.text) if title_el is not None else ""
            abstract = clean_text(abstract_el.text) if abstract_el is not None else ""
            url = url_el.text.strip() if url_el is not None else ""
            year = safe_year(published_el.text if published_el is not None else "")

            authors = []
            for author in entry.findall("atom:author", NS):
                name_el = author.find("atom:name", NS)
                if name_el is not None:
                    authors.append(name_el.text.strip())

            # Basic quality filter
            if not title or not abstract or len(abstract) < 50:
                continue

            papers.append({
                "title": title,
                "authors": authors[:3],
                "abstract": abstract,
                "url": url,
                "year": year,
                "source": "arXiv",
            })

        except Exception:
            continue  # skip bad entries safely

    # Politeness delay
    time.sleep(REQUEST_DELAY)

    return papers