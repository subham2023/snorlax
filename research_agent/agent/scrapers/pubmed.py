"""
PubMed / NCBI scraper — uses E-utilities (esearch + efetch) API.
"""

import time
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from rich.console import Console

console = Console()

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def search(query: str, max_results: int = 10,
           year_from: int | None = None, year_to: int | None = None) -> list[dict[str, Any]]:
    """
    Search PubMed for papers using E-utilities.
    Returns a list of normalized paper dicts.
    """
    # Step 1: esearch to get PMIDs
    search_params: dict[str, Any] = {
        "db": "pubmed",
        "term": query,
        "retmax": min(max_results, 50),
        "retmode": "xml",
        "sort": "relevance",
    }

    if year_from:
        search_params["mindate"] = f"{year_from}/01/01"
        search_params["datetype"] = "pdat"
    if year_to:
        search_params["maxdate"] = f"{year_to}/12/31"
        search_params["datetype"] = "pdat"

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(ESEARCH_URL, params=search_params)
            resp.raise_for_status()
    except Exception as exc:
        console.print(f"[yellow]⚠ PubMed esearch error: {exc}[/yellow]")
        return []

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError:
        console.print("[yellow]⚠ PubMed: failed to parse esearch XML[/yellow]")
        return []

    id_list = root.find("IdList")
    if id_list is None:
        return []

    pmids = [id_el.text for id_el in id_list.findall("Id") if id_el.text]
    if not pmids:
        return []

    time.sleep(0.5)  # Rate limit between esearch and efetch

    # Step 2: efetch to get full metadata
    fetch_params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
        "rettype": "abstract",
    }

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(EFETCH_URL, params=fetch_params)
            resp.raise_for_status()
    except Exception as exc:
        console.print(f"[yellow]⚠ PubMed efetch error: {exc}[/yellow]")
        return []

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError:
        console.print("[yellow]⚠ PubMed: failed to parse efetch XML[/yellow]")
        return []

    papers: list[dict[str, Any]] = []

    for article in root.findall(".//PubmedArticle"):
        medline = article.find("MedlineCitation")
        if medline is None:
            continue

        art = medline.find("Article")
        if art is None:
            continue

        # Title
        title_el = art.find("ArticleTitle")
        title = title_el.text.strip() if title_el is not None and title_el.text else ""

        # Abstract
        abstract_parts = []
        abstract_el = art.find("Abstract")
        if abstract_el is not None:
            for abs_text in abstract_el.findall("AbstractText"):
                if abs_text.text:
                    abstract_parts.append(abs_text.text.strip())
        abstract = " ".join(abstract_parts)

        # Authors
        authors_list = []
        author_list_el = art.find("AuthorList")
        if author_list_el is not None:
            for author_el in author_list_el.findall("Author"):
                last = author_el.find("LastName")
                fore = author_el.find("ForeName")
                name_parts = []
                if fore is not None and fore.text:
                    name_parts.append(fore.text)
                if last is not None and last.text:
                    name_parts.append(last.text)
                if name_parts:
                    authors_list.append(" ".join(name_parts))
        authors = ", ".join(authors_list)

        # Year
        year = None
        journal_el = art.find("Journal")
        if journal_el is not None:
            ji = journal_el.find("JournalIssue")
            if ji is not None:
                pd = ji.find("PubDate")
                if pd is not None:
                    year_el = pd.find("Year")
                    if year_el is not None and year_el.text:
                        try:
                            year = int(year_el.text)
                        except ValueError:
                            pass

        # DOI from ArticleIdList
        doi = ""
        pubmed_data = article.find("PubmedData")
        if pubmed_data is not None:
            article_id_list = pubmed_data.find("ArticleIdList")
            if article_id_list is not None:
                for aid in article_id_list.findall("ArticleId"):
                    if aid.get("IdType") == "doi" and aid.text:
                        doi = aid.text.strip()
                        break

        # PMID
        pmid_el = medline.find("PMID")
        pmid = pmid_el.text.strip() if pmid_el is not None and pmid_el.text else ""

        # Publication type
        pub_type_list = art.find("PublicationTypeList")
        paper_type = "research"
        if pub_type_list is not None:
            for pt in pub_type_list.findall("PublicationType"):
                if pt.text and "review" in pt.text.lower():
                    paper_type = "review"
                    break
                elif pt.text and "meta-analysis" in pt.text.lower():
                    paper_type = "meta-analysis"
                    break

        papers.append({
            "title": title,
            "authors": authors,
            "year": year,
            "abstract": abstract,
            "doi": doi,
            "pdf_url": "",  # PubMed doesn't provide direct PDFs
            "source": "pubmed",
            "paper_type": paper_type,
            "pmid": pmid,
            "open_access": False,
        })

    time.sleep(0.5)
    return papers
