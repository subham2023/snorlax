"""
arXiv scraper — searches the arXiv API and returns normalized paper dicts.
"""

import time
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from rich.console import Console

console = Console()

ARXIV_API = "http://export.arxiv.org/api/query"

ARXIV_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def search(query: str, max_results: int = 10,
           year_from: int | None = None, year_to: int | None = None) -> list[dict[str, Any]]:
    """
    Search arXiv for papers matching the query.
    Returns a list of normalized paper dicts.
    """
    params = {
        "search_query": query,
        "start": 0,
        "max_results": min(max_results, 50),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(ARXIV_API, params=params)
            resp.raise_for_status()
    except Exception as exc:
        console.print(f"[yellow]⚠ arXiv API error: {exc}[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError:
        console.print("[yellow]⚠ arXiv: failed to parse XML response[/yellow]")
        return []

    for entry in root.findall("atom:entry", ARXIV_NS):
        title_el = entry.find("atom:title", ARXIV_NS)
        title = title_el.text.strip().replace("\n", " ") if title_el is not None and title_el.text else ""

        summary_el = entry.find("atom:summary", ARXIV_NS)
        abstract = summary_el.text.strip().replace("\n", " ") if summary_el is not None and summary_el.text else ""

        # Authors
        authors_list = []
        for author_el in entry.findall("atom:author", ARXIV_NS):
            name_el = author_el.find("atom:name", ARXIV_NS)
            if name_el is not None and name_el.text:
                authors_list.append(name_el.text.strip())
        authors = ", ".join(authors_list)

        # Published date → year
        published_el = entry.find("atom:published", ARXIV_NS)
        year = None
        if published_el is not None and published_el.text:
            try:
                year = int(published_el.text[:4])
            except (ValueError, IndexError):
                pass

        # Year filter
        if year_from and year and year < year_from:
            continue
        if year_to and year and year > year_to:
            continue

        # arXiv ID
        id_el = entry.find("atom:id", ARXIV_NS)
        arxiv_id = ""
        if id_el is not None and id_el.text:
            arxiv_id = id_el.text.strip().split("/abs/")[-1]

        # PDF URL
        pdf_url = ""
        for link_el in entry.findall("atom:link", ARXIV_NS):
            if link_el.get("title") == "pdf":
                pdf_url = link_el.get("href", "")
                break

        # DOI
        doi_el = entry.find("arxiv:doi", ARXIV_NS)
        doi = doi_el.text.strip() if doi_el is not None and doi_el.text else ""

        # Categories → paper type hint
        categories = []
        for cat_el in entry.findall("atom:category", ARXIV_NS):
            term = cat_el.get("term", "")
            if term:
                categories.append(term)

        papers.append({
            "title": title,
            "authors": authors,
            "year": year,
            "abstract": abstract,
            "doi": doi,
            "pdf_url": pdf_url,
            "source": "arxiv",
            "paper_type": "preprint",
            "arxiv_id": arxiv_id,
            "categories": categories,
            "open_access": True,
        })

    time.sleep(0.5)  # Rate limit courtesy
    return papers
