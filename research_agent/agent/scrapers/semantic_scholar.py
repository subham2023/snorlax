"""
Semantic Scholar scraper — uses the S2 Graph API v1 for paper search.
"""

import time
from typing import Any

import httpx
from rich.console import Console

console = Console()

S2_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"

# Field list for the search endpoint
FIELDS = "title,authors,year,abstract,openAccessPdf,externalIds,publicationTypes,citationCount"

# Map research-agent paper types to S2 publicationTypes
TYPE_MAP = {
    "review": "Review",
    "survey": "Review",
    "research": "JournalArticle",
    "conference": "Conference",
    "meta-analysis": "Review",
}


def search(query: str, max_results: int = 10,
           year_from: int | None = None, year_to: int | None = None,
           paper_type: str | None = None) -> list[dict[str, Any]]:
    """
    Search Semantic Scholar for papers matching the query.
    Returns a list of normalized paper dicts.
    """
    params: dict[str, Any] = {
        "query": query,
        "limit": min(max_results, 100),
        "fields": FIELDS,
    }

    # Year filter
    if year_from or year_to:
        y_start = year_from or 1900
        y_end = year_to or 2099
        params["year"] = f"{y_start}-{y_end}"

    # Publication type filter
    if paper_type and paper_type in TYPE_MAP:
        params["publicationTypes"] = TYPE_MAP[paper_type]

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(S2_SEARCH_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        console.print(f"[yellow]⚠ Semantic Scholar API error: {exc}[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    for item in data.get("data", []):
        # Authors
        authors_list = [a.get("name", "") for a in item.get("authors", [])]
        authors = ", ".join(authors_list)

        # DOI
        external_ids = item.get("externalIds") or {}
        doi = external_ids.get("DOI", "")

        # Open access PDF
        oa_pdf = item.get("openAccessPdf") or {}
        pdf_url = oa_pdf.get("url", "")

        # Publication types
        pub_types = item.get("publicationTypes") or []
        detected_type = "research"
        if "Review" in pub_types:
            detected_type = "review"
        elif "Conference" in pub_types:
            detected_type = "conference"
        elif "JournalArticle" in pub_types:
            detected_type = "research"

        papers.append({
            "title": item.get("title", ""),
            "authors": authors,
            "year": item.get("year"),
            "abstract": item.get("abstract", ""),
            "doi": doi,
            "pdf_url": pdf_url,
            "source": "semantic_scholar",
            "paper_type": detected_type,
            "citation_count": item.get("citationCount", 0),
            "open_access": bool(pdf_url),
        })

    time.sleep(0.5)  # Rate limit courtesy
    return papers
