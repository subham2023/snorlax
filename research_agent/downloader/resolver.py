"""
PDF URL resolver — priority chain for finding downloadable PDF URLs.
"""

from typing import Any

import httpx
from rich.console import Console

from agent.scrapers.unpaywall import get_pdf_url as unpaywall_lookup
from storage.config import Config

console = Console()


def resolve_pdf_url(paper: dict[str, Any]) -> str | None:
    """
    Attempt to resolve a direct PDF download URL for a paper.

    Priority chain:
    1. Direct pdf_url from source API
    2. Unpaywall lookup by DOI
    3. CORE downloadUrl
    4. Sci-Hub fallback (if enabled in config)
    """
    # Priority 1: Direct PDF URL from source
    pdf_url = paper.get("pdf_url", "")
    if pdf_url and pdf_url.strip():
        return pdf_url.strip()

    doi = paper.get("doi", "")

    # Priority 2: Unpaywall
    if doi:
        oa_url = unpaywall_lookup(doi)
        if oa_url:
            return oa_url

    # Priority 3: CORE downloadUrl
    download_url = paper.get("download_url", "")
    if download_url and download_url.strip():
        return download_url.strip()

    # Priority 4: Sci-Hub fallback
    config = Config()
    if config.sci_hub_fallback and doi:
        sci_hub_url = _try_sci_hub(doi)
        if sci_hub_url:
            return sci_hub_url

    return None


def _try_sci_hub(doi: str) -> str | None:
    """
    Attempt to resolve a PDF from Sci-Hub mirrors.
    Only called if sci_hub_fallback is enabled in config.
    """
    mirrors = [
        "https://sci-hub.se",
        "https://sci-hub.st",
        "https://sci-hub.ru",
    ]

    for mirror in mirrors:
        try:
            url = f"{mirror}/{doi}"
            with httpx.Client(timeout=15, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    # Parse for PDF embed URL
                    from bs4 import BeautifulSoup

                    soup = BeautifulSoup(resp.text, "lxml")
                    embed = soup.find("embed", {"type": "application/pdf"})
                    if embed and embed.get("src"):
                        src = embed["src"]
                        if src.startswith("//"):
                            return f"https:{src}"
                        elif src.startswith("http"):
                            return src
                        else:
                            return f"{mirror}{src}"

                    # Try iframe
                    iframe = soup.find("iframe", {"id": "pdf"})
                    if iframe and iframe.get("src"):
                        src = iframe["src"]
                        if src.startswith("//"):
                            return f"https:{src}"
                        elif src.startswith("http"):
                            return src
        except Exception:
            continue

    return None
