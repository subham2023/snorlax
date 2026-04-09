"""
research-agent — AI-powered CLI for searching, ranking, and downloading research papers.

This is the main entry point. Install with `pip install -e .` then run `research-agent`.
"""

import json
import os
import platform
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from agent.deduplicator import deduplicate
from agent.gemini_brain import GeminiBrain
from agent.query_planner import build_queries, get_result_count, get_year_filter
from agent.scrapers import (
    arxiv_scraper,
    core_ac,
    google_scholar,
    openalex,
    pubmed,
    semantic_scholar,
)
from downloader.pdf_downloader import batch_download
from downloader.resolver import resolve_pdf_url
from storage.config import Config
from storage.db import (
    clear_db as db_clear,
    get_history,
    get_recent_downloads,
    get_session,
    init_db,
    log_download,
    log_session,
)
from ui.display import (
    console as ui_console,
    prompt_filters,
    prompt_selection,
    show_banner,
    show_download_progress,
    show_download_summary,
    show_downloads_table,
    show_history_table,
    show_results_table,
    show_search_prompt,
    show_suggestions,
    show_thought_process,
    show_welcome_screen,
)

app = typer.Typer(
    name="research-agent",
    help="AI-powered research paper search, ranking, and download agent.",
    add_completion=False,
    no_args_is_help=False,
)
console = Console()


def _run_scraper(source: str, query: str, count: int,
                 year_from: int | None, year_to: int | None,
                 paper_type: str | None) -> list[dict]:
    """Run a single scraper and return results. Never raises."""
    try:
        match source:
            case "arxiv":
                return arxiv_scraper.search(query, max_results=count,
                                           year_from=year_from, year_to=year_to)
            case "semantic_scholar":
                return semantic_scholar.search(query, max_results=count,
                                              year_from=year_from, year_to=year_to,
                                              paper_type=paper_type)
            case "pubmed":
                return pubmed.search(query, max_results=count,
                                    year_from=year_from, year_to=year_to)
            case "core":
                return core_ac.search(query, max_results=count,
                                     year_from=year_from, year_to=year_to)
            case "openalex":
                return openalex.search(query, max_results=count,
                                      year_from=year_from, year_to=year_to,
                                      paper_type=paper_type)
            case "google_scholar":
                return google_scholar.search(query, max_results=count)
            case _:
                return []
    except Exception as exc:
        console.print(f"[yellow]⚠ {source} scraper error: {exc}[/yellow]")
        return []


def _execute_search(
    query: str,
    paper_type: str | None = None,
    count: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
    sources: str | None = None,
    auto_download: bool = False,
    output_dir: str | None = None,
) -> None:
    """Core search pipeline — shared by both CLI and interactive mode."""
    init_db()
    config = Config()

    # Determine output directory
    out_dir = output_dir or config.default_output_dir
    topic_slug = re.sub(r"[^a-z0-9]+", "_", query.lower())[:50].strip("_")
    final_output_dir = Path(out_dir) / topic_slug

    # Step 1: Parse intent with LLM
    brain = GeminiBrain()

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]Parsing search intent with AI...[/bold cyan]"),
        console=console,
        transient=True,
    ) as progress:
        progress.add_task("parsing", total=None)
        intent = brain.parse_intent(query, count=count, paper_type=paper_type,
                                    year_from=from_year, year_to=to_year)

    # Step 2: Build source-specific queries
    queries = build_queries(intent)
    max_results = get_result_count(intent)
    year_from_val, year_to_val = get_year_filter(intent)
    paper_type_val = intent.get("paper_type", "any")

    # Determine which sources to search
    all_sources = ["arxiv", "semantic_scholar", "pubmed", "core", "openalex", "google_scholar"]
    if sources:
        selected_sources = [s.strip() for s in sources.split(",") if s.strip() in all_sources]
    elif config.preferred_sources != "all":
        selected_sources = [s.strip() for s in config.preferred_sources.split(",")
                           if s.strip() in all_sources]
    else:
        selected_sources = all_sources

    # Show Scholar's thought process
    thought = intent.get("thought_process", "")
    show_thought_process(
        thought=thought,
        keywords=intent.get("keywords", []),
        sources=selected_sources,
    )

    console.print(f"[dim]Type: {intent.get('paper_type', 'any')} | "
                  f"Years: {intent.get('year_from', 'any')}–{intent.get('year_to', 'any')}[/dim]\n")

    # Step 3: Concurrently query all sources
    all_papers: list[dict] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]Searching academic sources...[/bold cyan]"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("searching", total=len(selected_sources))

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {}
            for src in selected_sources:
                q = queries.get(src, " ".join(intent.get("keywords", [])))
                future = executor.submit(
                    _run_scraper, src, q, max_results,
                    year_from_val, year_to_val, paper_type_val
                )
                futures[future] = src

            for future in as_completed(futures):
                src_name = futures[future]
                try:
                    results = future.result()
                    all_papers.extend(results)
                    console.print(f"  [dim]✓ {src_name}: {len(results)} papers[/dim]")
                except Exception as exc:
                    console.print(f"  [yellow]⚠ {src_name}: {exc}[/yellow]")
                progress.advance(task)

    console.print(f"\n[dim]Total raw results: {len(all_papers)}[/dim]")

    # Step 3.5: Google Scholar fallback
    if len(all_papers) < 3 and "google_scholar" not in selected_sources:
        console.print("[dim]Few results — trying Google Scholar fallback...[/dim]")
        gs_query = queries.get("google_scholar", " ".join(intent.get("keywords", [])))
        gs_results = _run_scraper("google_scholar", gs_query, max_results, year_from_val, year_to_val, paper_type_val)
        all_papers.extend(gs_results)
        console.print(f"  [dim]✓ google_scholar: {len(gs_results)} papers[/dim]")

    if not all_papers:
        console.print("\n[bold yellow]No results found from any source.[/bold yellow]")
        console.print("[dim]Try broadening your search terms or adjusting filters.[/dim]\n")

        # Ask LLM for alternative suggestions
        suggestions = brain.suggest_related_terms(intent)
        show_suggestions(suggestions)
        return

    # Step 4: Deduplicate
    deduped = deduplicate(all_papers)
    console.print(f"[dim]After deduplication: {len(deduped)} unique papers[/dim]\n")

    # Step 5: LLM ranking
    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]Ranking papers by relevance with AI...[/bold cyan]"),
        console=console,
        transient=True,
    ) as progress:
        progress.add_task("ranking", total=None)
        ranked = brain.rank_papers(deduped, intent)

    # Limit to requested count
    ranked = ranked[:count]

    # Step 6: Display results
    show_results_table(ranked)

    # Show related suggestions
    suggestions = brain.suggest_related_terms(intent)
    show_suggestions(suggestions)

    # Log session
    session_id = log_session(query, intent, len(ranked))

    # Step 7: Prompt for download selection
    if auto_download:
        selection = "all"
    else:
        selection = prompt_selection(len(ranked))

    if selection == "none":
        console.print("[dim]Download cancelled.[/dim]\n")
        return

    # Determine which papers to download
    if selection == "all":
        selected_papers = ranked
    else:
        selected_papers = [ranked[i - 1] for i in selection if 1 <= i <= len(ranked)]

    if not selected_papers:
        console.print("[dim]No valid papers selected.[/dim]\n")
        return

    # Step 8: Resolve PDF URLs and download
    console.print(f"\n[bold]Downloading {len(selected_papers)} paper(s)...[/bold]\n")

    for paper in selected_papers:
        with Progress(
            SpinnerColumn(),
            TextColumn(f"[dim]Resolving PDF for: {paper.get('title', '')[:50]}...[/dim]"),
            console=console,
            transient=True,
        ) as progress:
            progress.add_task("resolving", total=None)
            resolved_url = resolve_pdf_url(paper)
            paper["resolved_pdf_url"] = resolved_url

    downloaded_papers = batch_download(selected_papers, final_output_dir)

    # Log downloads and show summary
    success_count = 0
    fail_count = 0
    no_url_count = 0

    for paper in downloaded_papers:
        status = paper.get("download_status", "failed")

        if status == "success":
            success_count += 1
            show_download_progress(paper.get("title", ""), "success")
            log_download(
                title=paper.get("title", ""),
                doi=paper.get("doi"),
                authors=paper.get("authors", ""),
                year=paper.get("year"),
                source=paper.get("source", ""),
                paper_type=paper.get("paper_type", ""),
                local_path=paper.get("local_path", ""),
                relevance_score=paper.get("relevance_score", 0),
                session_id=session_id,
            )
        elif status == "no_url":
            no_url_count += 1
            show_download_progress(paper.get("title", ""), "no_url")
        else:
            fail_count += 1
            show_download_progress(paper.get("title", ""), "failed")

    console.print()
    show_download_summary(success_count, fail_count, no_url_count, str(final_output_dir))


@app.callback(invoke_without_command=True)
def go(ctx: typer.Context) -> None:
    """Launch interactive search mode (default when no subcommand is given)."""
    if ctx.invoked_subcommand is not None:
        return

    show_welcome_screen()
    init_db()

    while True:
        query = show_search_prompt()

        # quit
        if query is None:
            console.print("\n  [bold cyan]👋 Goodbye! Happy researching.[/bold cyan]\n")
            raise typer.Exit()

        # empty input — ask again
        if query == "":
            continue

        # Handle special commands
        cmd = query.lower().strip()
        if cmd in ("downloads", "library", "papers"):
            downloads = get_recent_downloads(limit=20)
            show_downloads_table(downloads)
            continue
        if cmd in ("history", "sessions"):
            sessions = get_history(limit=20)
            show_history_table(sessions)
            continue
        if cmd == "help":
            console.print("\n  [bold]Available commands:[/bold]")
            console.print("  [cyan]•[/cyan] Type any search query to find papers")
            console.print("  [cyan]•[/cyan] [bold]downloads[/bold] / [bold]library[/bold] — view your downloaded papers")
            console.print("  [cyan]•[/cyan] [bold]history[/bold] / [bold]sessions[/bold] — view past search sessions")
            console.print("  [cyan]•[/cyan] [bold]quit[/bold] / [bold]exit[/bold] — leave Snorlax\n")
            continue

        # Get optional filters
        filters = prompt_filters()

        try:
            _execute_search(
                query=query,
                paper_type=filters["type"],
                count=filters["count"],
                from_year=filters["from_year"],
                to_year=filters["to_year"],
            )
        except Exception as exc:
            console.print(f"\n  [red]Error during search: {exc}[/red]\n")

        console.print()


@app.command()
def search(
    query: str = typer.Argument(..., help="Natural language search query"),
    type: Optional[str] = typer.Option(
        None, "--type", "-t",
        help="Paper type: review, research, survey, conference, preprint, meta-analysis, any"
    ),
    count: int = typer.Option(10, "--count", "-c", help="Number of results to show"),
    from_year: Optional[int] = typer.Option(None, "--from-year", "-f", help="Start year filter"),
    to_year: Optional[int] = typer.Option(None, "--to-year", "-y", help="End year filter"),
    sources: Optional[str] = typer.Option(
        None, "--sources", "-s",
        help="Comma-separated source list: arxiv,semantic_scholar,pubmed,core,openalex,google_scholar"
    ),
    auto_download: bool = typer.Option(False, "--auto-download", "-a", help="Download all without prompting"),
    output_dir: Optional[str] = typer.Option(None, "--output-dir", "-o", help="Custom output directory"),
) -> None:
    """Search for research papers across multiple academic sources."""
    show_banner()
    _execute_search(
        query=query,
        paper_type=type,
        count=count,
        from_year=from_year,
        to_year=to_year,
        sources=sources,
        auto_download=auto_download,
        output_dir=output_dir,
    )


@app.command()
def history(
    limit: int = typer.Option(20, "--limit", "-l", help="Number of sessions to show"),
) -> None:
    """Show past search sessions from the local database."""
    init_db()
    show_banner()
    sessions = get_history(limit=limit)
    show_history_table(sessions)


@app.command()
def rerun(
    session_id: str = typer.Argument(..., help="Session ID to re-execute (partial match supported)"),
) -> None:
    """Re-execute a past search session."""
    init_db()
    show_banner()

    # Try partial match
    sessions = get_history(limit=100)
    match = None
    for s in sessions:
        if s["id"].startswith(session_id):
            match = s
            break

    if not match:
        full_session = get_session(session_id)
        if full_session:
            match = full_session

    if not match:
        console.print(f"[red]Session '{session_id}' not found.[/red]")
        raise typer.Exit(1)

    query = match.get("query", "")
    intent_json = match.get("intent_json", "{}")

    console.print(f"[bold]Re-running search:[/bold] {query}\n")

    try:
        intent = json.loads(intent_json)
    except json.JSONDecodeError:
        intent = {}

    # Re-invoke the search command
    search(
        query=query,
        type=intent.get("paper_type"),
        count=intent.get("count", 10),
        from_year=intent.get("year_from"),
        to_year=intent.get("year_to"),
    )


@app.command(name="config")
def open_config() -> None:
    """Open the config file in the default editor."""
    config = Config()
    config_path = config.config_path
    console.print(f"[bold]Config file:[/bold] {config_path}\n")

    if not config_path.exists():
        # Force creation with defaults
        config._save()
        console.print("[dim]Created default config file.[/dim]")

    # Open in default editor
    try:
        if platform.system() == "Windows":
            os.startfile(str(config_path))
        elif platform.system() == "Darwin":
            subprocess.run(["open", str(config_path)])
        else:
            editor = os.getenv("EDITOR", "nano")
            subprocess.run([editor, str(config_path)])
        console.print("[green]Opened in editor.[/green]")
    except Exception as exc:
        console.print(f"[yellow]Could not open editor: {exc}[/yellow]")
        console.print(f"[dim]Manually edit: {config_path}[/dim]")


@app.command(name="clear-db")
def clear_database() -> None:
    """Wipe the local SQLite database after confirmation."""
    init_db()
    show_banner()

    confirm = typer.confirm("⚠ This will delete ALL search history and download logs. Continue?")
    if confirm:
        db_clear()
        console.print("[green]✓ Database cleared.[/green]\n")
    else:
        console.print("[dim]Cancelled.[/dim]\n")


if __name__ == "__main__":
    app()
