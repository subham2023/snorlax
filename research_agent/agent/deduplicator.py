"""
Deduplicator — removes duplicate papers by DOI and title similarity.
"""

import difflib
from typing import Any


def _metadata_score(paper: dict[str, Any]) -> int:
    """Score a paper by how much metadata it has (higher = more complete)."""
    score = 0
    if paper.get("abstract"):
        score += 3
    if paper.get("pdf_url"):
        score += 3
    if paper.get("doi"):
        score += 2
    if paper.get("authors"):
        score += 1
    if paper.get("year"):
        score += 1
    return score


def _normalize_title(title: str) -> str:
    """Normalize a title for comparison."""
    return " ".join(title.lower().strip().split())


def deduplicate(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Remove duplicate papers using a two-pass approach:
    1. Exact DOI match → keep the one with most metadata.
    2. Title similarity > 0.85 → keep the one with most metadata.
    """
    if not papers:
        return papers

    # --- Pass 1: Group by exact DOI ---
    doi_groups: dict[str, list[dict[str, Any]]] = {}
    no_doi: list[dict[str, Any]] = []

    for paper in papers:
        doi = paper.get("doi")
        if doi and doi.strip():
            doi_key = doi.strip().lower()
            doi_groups.setdefault(doi_key, []).append(paper)
        else:
            no_doi.append(paper)

    # Keep the best paper from each DOI group
    deduped: list[dict[str, Any]] = []
    for group in doi_groups.values():
        best = max(group, key=_metadata_score)
        # Merge pdf_url from other entries if the best doesn't have one
        if not best.get("pdf_url"):
            for p in group:
                if p.get("pdf_url"):
                    best["pdf_url"] = p["pdf_url"]
                    break
        deduped.append(best)

    deduped.extend(no_doi)

    # --- Pass 2: Fuzzy title dedup ---
    final: list[dict[str, Any]] = []
    seen_titles: list[str] = []

    for paper in deduped:
        title = _normalize_title(paper.get("title", ""))
        if not title:
            final.append(paper)
            continue

        is_dup = False
        for i, seen in enumerate(seen_titles):
            ratio = difflib.SequenceMatcher(None, title, seen).ratio()
            if ratio > 0.85:
                # Keep whichever has more metadata
                if _metadata_score(paper) > _metadata_score(final[i]):
                    if not paper.get("pdf_url") and final[i].get("pdf_url"):
                        paper["pdf_url"] = final[i]["pdf_url"]
                    final[i] = paper
                    seen_titles[i] = title
                else:
                    if not final[i].get("pdf_url") and paper.get("pdf_url"):
                        final[i]["pdf_url"] = paper["pdf_url"]
                is_dup = True
                break

        if not is_dup:
            final.append(paper)
            seen_titles.append(title)

    return final
