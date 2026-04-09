"""
PDF downloader — streams PDFs with progress bar and robust error handling.
"""

import re
from pathlib import Path
from typing import Any

import httpx
from rich.console import Console
from tqdm import tqdm

console = Console()

# Headers that mimic a browser for better compatibility
DOWNLOAD_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/pdf,*/*",
}


def sanitize_filename(title: str, max_length: int = 120) -> str:
    """Sanitize a paper title into a safe filename."""
    # Remove/replace special characters
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title)
    clean = re.sub(r"\s+", "_", clean.strip())
    clean = re.sub(r"_+", "_", clean)

    # Truncate
    if len(clean) > max_length:
        clean = clean[:max_length].rstrip("_")

    if not clean:
        clean = "untitled_paper"

    return f"{clean}.pdf"


def download_pdf(url: str, title: str, output_dir: str | Path) -> str | None:
    """
    Download a PDF from the given URL with a progress bar.

    Args:
        url: Direct URL to the PDF file.
        title: Paper title (used for filename).
        output_dir: Directory to save the PDF in.

    Returns:
        Absolute path to the saved file, or None if download failed.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    filename = sanitize_filename(title)
    filepath = output_path / filename

    # Skip if already downloaded
    if filepath.exists() and filepath.stat().st_size > 0:
        console.print(f"  [dim]Already exists: {filepath.name}[/dim]")
        return str(filepath)

    try:
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            with client.stream("GET", url, headers=DOWNLOAD_HEADERS) as resp:
                resp.raise_for_status()

                # Get file size for progress bar
                total_size = int(resp.headers.get("content-length", 0))

                with open(filepath, "wb") as f:
                    with tqdm(
                        total=total_size or None,
                        unit="B",
                        unit_scale=True,
                        unit_divisor=1024,
                        desc=f"  ↓ {filename[:50]}",
                        leave=True,
                        ncols=80,
                    ) as pbar:
                        for chunk in resp.iter_bytes(chunk_size=8192):
                            f.write(chunk)
                            pbar.update(len(chunk))

        # Verify the file has content
        if filepath.stat().st_size < 1024:
            # File too small — probably an error page, not a PDF
            console.print(f"  [yellow]⚠ Downloaded file too small, may not be a valid PDF[/yellow]")

        return str(filepath)

    except httpx.HTTPStatusError as exc:
        console.print(f"  [red]✗ Download HTTP error {exc.response.status_code}: {url}[/red]")
    except httpx.TimeoutException:
        console.print(f"  [red]✗ Download timed out: {url}[/red]")
    except Exception as exc:
        console.print(f"  [red]✗ Download failed: {exc}[/red]")

    # Clean up partial file
    if filepath.exists():
        try:
            filepath.unlink()
        except OSError:
            pass

    return None


def batch_download(
    papers: list[dict[str, Any]],
    output_dir: str | Path,
    max_concurrent: int = 3,
) -> list[dict[str, Any]]:
    """
    Download PDFs for a list of papers sequentially.
    Updates each paper dict with 'local_path' and 'download_status' keys.

    Returns the updated paper list.
    """
    results = []
    for paper in papers:
        pdf_url = paper.get("resolved_pdf_url") or paper.get("pdf_url", "")
        title = paper.get("title", "Untitled")

        if not pdf_url:
            paper["local_path"] = ""
            paper["download_status"] = "no_url"
            results.append(paper)
            continue

        local_path = download_pdf(pdf_url, title, output_dir)

        if local_path:
            paper["local_path"] = local_path
            paper["download_status"] = "success"
        else:
            paper["local_path"] = ""
            paper["download_status"] = "failed"

        results.append(paper)

    return results
