"""
Google Scholar scraper — uses the `scholarly` library as a fallback source.
Only invoked when other sources return < 3 results.
"""

import time
from typing import Any

from rich.console import Console

console = Console()


def search(query: str, max_results: int = 10) -> list[dict[str, Any]]:
    """
    Search Google Scholar using the `scholarly` library.
    This is a fallback source — wraps calls in try/except for graceful degradation.
    """
    try:
        from scholarly import scholarly as scholar_api
    except ImportError:
        console.print("[yellow]⚠ Google Scholar: 'scholarly' package not installed[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    try:
        search_results = scholar_api.search_pubs(query)

        for i, result in enumerate(search_results):
            if i >= max_results:
                break

            bib = result.get("bib", {})

            # Title
            title = bib.get("title", "")

            # Authors
            authors_raw = bib.get("author", [])
            if isinstance(authors_raw, list):
                authors = ", ".join(authors_raw)
            else:
                authors = str(authors_raw)

            # Year
            year = None
            year_str = bib.get("pub_year", "") or bib.get("year", "")
            if year_str:
                try:
                    year = int(year_str)
                except ValueError:
                    pass

            # Abstract
            abstract = bib.get("abstract", "")

            # URL (not usually a direct PDF)
            url = result.get("pub_url", "") or result.get("eprint_url", "")
            pdf_url = result.get("eprint_url", "")

            papers.append({
                "title": title,
                "authors": authors,
                "year": year,
                "abstract": abstract,
                "doi": "",
                "pdf_url": pdf_url or "",
                "source": "google_scholar",
                "paper_type": "research",
                "open_access": bool(pdf_url),
            })

            time.sleep(0.5)  # Rate limit between results

    except Exception as exc:
        console.print(f"[yellow]⚠ Google Scholar error: {exc}[/yellow]")

    return papers
