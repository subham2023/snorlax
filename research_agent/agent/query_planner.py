"""
Query planner — builds source-specific optimized search queries from structured intent.
"""

from typing import Any


def build_queries(intent: dict[str, Any]) -> dict[str, str]:
    """
    Convert a structured search intent into API-specific query strings
    for each academic source.

    Returns a dict mapping source name → query string.
    """
    keywords = intent.get("keywords", [])
    paper_type = intent.get("paper_type", "any")
    domain_hint = intent.get("domain_hint", "any")
    boolean_query = intent.get("boolean_query", " AND ".join(keywords))

    queries: dict[str, str] = {}

    # --- arXiv ---
    arxiv_parts = []
    for kw in keywords:
        arxiv_parts.append(f'all:"{kw}"')
    arxiv_query = " AND ".join(arxiv_parts)

    # Map domain hint to arXiv categories
    domain_to_arxiv_cat = {
        "cs": "cs.*",
        "bio": "q-bio.*",
        "medicine": "q-bio.*",
        "physics": "physics.*",
        "economics": "econ.*",
        "math": "math.*",
    }
    if domain_hint in domain_to_arxiv_cat:
        arxiv_query += f" AND cat:{domain_to_arxiv_cat[domain_hint]}"

    queries["arxiv"] = arxiv_query

    # --- Semantic Scholar ---
    ss_query = " ".join(keywords)
    queries["semantic_scholar"] = ss_query

    # --- PubMed ---
    pubmed_parts = []
    for kw in keywords:
        pubmed_parts.append(f"{kw}[Title/Abstract]")
    pubmed_query = " AND ".join(pubmed_parts)

    # Map paper type to PubMed filters
    pubmed_type_map = {
        "review": " AND Review[pt]",
        "meta-analysis": " AND Meta-Analysis[pt]",
        "survey": " AND Review[pt]",
    }
    if paper_type in pubmed_type_map:
        pubmed_query += pubmed_type_map[paper_type]

    queries["pubmed"] = pubmed_query

    # --- CORE ---
    queries["core"] = boolean_query

    # --- OpenAlex ---
    queries["openalex"] = " ".join(keywords)

    # --- Google Scholar ---
    gs_query = " ".join(keywords)
    if paper_type and paper_type != "any":
        gs_query += f" {paper_type}"
    queries["google_scholar"] = gs_query

    return queries


def get_year_filter(intent: dict[str, Any]) -> tuple[int | None, int | None]:
    """Extract year range from intent."""
    return intent.get("year_from"), intent.get("year_to")


def get_result_count(intent: dict[str, Any]) -> int:
    """Get the desired number of results from intent."""
    return min(int(intent.get("count", 10)), 50)
