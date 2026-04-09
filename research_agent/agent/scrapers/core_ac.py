"""
CORE.ac.uk scraper — uses CORE API v3 for open-access research papers.
"""

import time
from typing import Any

import httpx
from rich.console import Console

from storage.config import Config

console = Console()

CORE_API_URL = "https://api.core.ac.uk/v3/search/works"


def search(query: str, max_results: int = 10,
           year_from: int | None = None, year_to: int | None = None) -> list[dict[str, Any]]:
    """
    Search CORE.ac.uk for open-access papers.
    Requires CORE_API_KEY to be set.
    Returns a list of normalized paper dicts.
    """
    config = Config()
    api_key = config.core_api_key

    if not api_key:
        console.print("[dim]ℹ CORE: no API key configured, skipping[/dim]")
        return []

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Build query with year filters
    full_query = query
    if year_from and year_to:
        full_query += f" AND yearPublished>={year_from} AND yearPublished<={year_to}"
    elif year_from:
        full_query += f" AND yearPublished>={year_from}"
    elif year_to:
        full_query += f" AND yearPublished<={year_to}"

    payload = {
        "q": full_query,
        "limit": min(max_results, 50),
        "scroll": False,
    }

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.post(CORE_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        console.print(f"[yellow]⚠ CORE API error: {exc}[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    for item in data.get("results", []):
        # Authors
        authors_list = []
        for author in item.get("authors", []):
            name = author.get("name", "")
            if name:
                authors_list.append(name)
        authors = ", ".join(authors_list)

        # DOI
        doi = ""
        for identifier in item.get("identifiers", []):
            if isinstance(identifier, str) and identifier.startswith("10."):
                doi = identifier
                break

        # Direct download URL
        download_url = item.get("downloadUrl", "") or ""
        source_pdf = item.get("sourceFulltextUrls", [])
        pdf_url = download_url
        if not pdf_url and source_pdf and len(source_pdf) > 0:
            pdf_url = source_pdf[0]

        papers.append({
            "title": item.get("title", ""),
            "authors": authors,
            "year": item.get("yearPublished"),
            "abstract": item.get("abstract", ""),
            "doi": doi,
            "pdf_url": pdf_url,
            "source": "core",
            "paper_type": "research",
            "download_url": download_url,
            "open_access": bool(pdf_url),
        })

    time.sleep(0.5)
    return papers
