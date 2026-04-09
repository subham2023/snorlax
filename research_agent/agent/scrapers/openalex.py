"""
OpenAlex scraper — uses the OpenAlex REST API for academic papers.
"""

import time
from typing import Any

import httpx
from rich.console import Console

console = Console()

OPENALEX_URL = "https://api.openalex.org/works"

# Map research-agent paper types to OpenAlex type filter
TYPE_MAP = {
    "review": "review",
    "survey": "review",
    "research": "journal-article",
    "conference": "proceedings-article",
    "preprint": "posted-content",
}


def search(query: str, max_results: int = 10,
           year_from: int | None = None, year_to: int | None = None,
           paper_type: str | None = None) -> list[dict[str, Any]]:
    """
    Search OpenAlex for papers matching the query.
    Returns a list of normalized paper dicts.
    """
    params: dict[str, Any] = {
        "search": query,
        "per_page": min(max_results, 50),
        "sort": "relevance_score:desc",
        "mailto": "research-agent@example.com",  # Polite pool
    }

    # Build filter string
    filters = []
    if year_from and year_to:
        filters.append(f"publication_year:{year_from}-{year_to}")
    elif year_from:
        filters.append(f"publication_year:{year_from}-")
    elif year_to:
        filters.append(f"publication_year:-{year_to}")

    if paper_type and paper_type in TYPE_MAP:
        filters.append(f"type:{TYPE_MAP[paper_type]}")

    if filters:
        params["filter"] = ",".join(filters)

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(OPENALEX_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        console.print(f"[yellow]⚠ OpenAlex API error: {exc}[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    for item in data.get("results", []):
        # Title
        title = item.get("title", "") or ""

        # Authors
        authors_list = []
        for authorship in item.get("authorships", []):
            author = authorship.get("author", {})
            name = author.get("display_name", "")
            if name:
                authors_list.append(name)
        authors = ", ".join(authors_list[:10])  # Cap at 10 authors

        # DOI
        doi_raw = item.get("doi", "") or ""
        doi = doi_raw.replace("https://doi.org/", "")

        # Open access PDF
        oa = item.get("open_access", {}) or {}
        oa_url = oa.get("oa_url", "") or ""
        pdf_url = ""

        # Check primary location for PDF
        primary = item.get("primary_location") or {}
        if primary:
            pdf_url = primary.get("pdf_url", "") or ""
        if not pdf_url:
            pdf_url = oa_url

        # Year
        year = item.get("publication_year")

        # Type
        work_type = item.get("type", "")
        detected_type = "research"
        if work_type == "review":
            detected_type = "review"
        elif work_type == "proceedings-article":
            detected_type = "conference"
        elif work_type == "posted-content":
            detected_type = "preprint"

        # Citation count
        citation_count = item.get("cited_by_count", 0)

        papers.append({
            "title": title,
            "authors": authors,
            "year": year,
            "abstract": "",  # OpenAlex doesn't return abstracts in search results
            "doi": doi,
            "pdf_url": pdf_url,
            "source": "openalex",
            "paper_type": detected_type,
            "citation_count": citation_count,
            "open_access": bool(pdf_url) or oa.get("is_oa", False),
        })

    time.sleep(0.5)
    return papers
