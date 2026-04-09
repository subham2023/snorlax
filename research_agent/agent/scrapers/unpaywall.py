"""
Unpaywall API — resolves DOIs to open-access PDF URLs.
"""

import httpx
from rich.console import Console

from storage.config import Config

console = Console()

UNPAYWALL_URL = "https://api.unpaywall.org/v2/{doi}"


def get_pdf_url(doi: str, email: str | None = None) -> str | None:
    """
    Look up a DOI on Unpaywall and return the best open-access PDF URL.
    Returns None if no OA version is found or if the request fails.
    """
    if not doi or not doi.strip():
        return None

    config = Config()
    email = email or config.unpaywall_email or "research-agent@example.com"

    url = UNPAYWALL_URL.format(doi=doi.strip())
    params = {"email": email}

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        console.print(f"[dim]⚠ Unpaywall lookup failed for {doi}: {exc}[/dim]")
        return None

    # Try best_oa_location first
    best_oa = data.get("best_oa_location")
    if best_oa:
        pdf_url = best_oa.get("url_for_pdf") or best_oa.get("url")
        if pdf_url:
            return pdf_url

    # Fall back to iterating all OA locations
    for location in data.get("oa_locations", []):
        pdf_url = location.get("url_for_pdf") or location.get("url")
        if pdf_url:
            return pdf_url

    return None
