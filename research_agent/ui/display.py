"""
UI display components — Rich-powered terminal output for research-agent.
"""

from typing import Any

from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

custom_theme = Theme({
    "score.high": "bold green",
    "score.medium": "bold yellow",
    "score.low": "bold red",
    "info": "dim cyan",
})

console = Console(theme=custom_theme)

VERSION = "1.0.0"

BANNER = r"""
[bold cyan]
      ╭━━━━━━━━╮
      ┃ ╰ ‿ ╯  ┃       ╔═╗┌┐┌┌─┐┬─┐┬  ┌─┐─┐ ┬
      ┃  ━━━━  ┃       ╚═╗││││ │├┬┘│  ├─┤┌┴┬┘
   ╭━━┻━━━━━━━━┻━━╮    ╚═╝┘└┘└─┘┴└─┴─┘┴ ┴┴ └─
   ┃  ╭──╮  ╭──╮  ┃
   ┃  ╰──╯  ╰──╯  ┃
   ╰━━━━━━━━━━━━━━━╯    z z Z Z . . .
[/bold cyan]
[dim]  AI-Powered Research Paper Discovery Engine[/dim]
[dim]  Version {version}[/dim]
"""


def show_banner() -> None:
    """Display the stylized Snorlax ASCII banner with version."""
    console.print(BANNER.format(version=VERSION))
    console.print()


def show_results_table(papers: list[dict[str, Any]]) -> None:
    """
    Display search results as a rich color-coded table.
    Columns: Rank, Title, Authors, Year, Source, Type, Relevance, OA
    """
    if not papers:
        console.print("\n[bold yellow]⚠ No results found.[/bold yellow]\n")
        return

    table = Table(
        title="\n📚 Search Results",
        show_header=True,
        header_style="bold magenta",
        border_style="bright_blue",
        show_lines=True,
        padding=(0, 1),
    )

    table.add_column("#", style="bold", width=4, justify="center")
    table.add_column("Title", style="white", min_width=30, max_width=55)
    table.add_column("Authors", style="dim", max_width=25)
    table.add_column("Year", style="cyan", width=6, justify="center")
    table.add_column("Source", style="blue", width=12)
    table.add_column("Type", style="dim", width=10)
    table.add_column("Score", width=7, justify="center")
    table.add_column("OA", width=4, justify="center")

    for i, paper in enumerate(papers, 1):
        score = paper.get("relevance_score", 0)

        # Color-code the score
        if score >= 75:
            score_text = Text(str(score), style="score.high")
        elif score >= 50:
            score_text = Text(str(score), style="score.medium")
        else:
            score_text = Text(str(score), style="score.low")

        # Open access indicator
        oa = "✓" if paper.get("open_access") or paper.get("pdf_url") else "✗"
        oa_style = "green" if oa == "✓" else "red"

        # Truncate long fields
        title = paper.get("title", "")[:80]
        authors = paper.get("authors", "")
        if len(authors) > 40:
            authors = authors[:37] + "..."

        source_display = paper.get("source", "").replace("_", " ").title()

        table.add_row(
            str(i),
            title,
            authors,
            str(paper.get("year", "N/A")),
            source_display,
            paper.get("paper_type", "N/A"),
            score_text,
            Text(oa, style=oa_style),
        )

    console.print(table)
    console.print()


def show_download_progress(title: str, status: str = "downloading") -> None:
    """Show a download status line."""
    if status == "success":
        console.print(f"  [green]✓[/green] {title[:60]}")
    elif status == "failed":
        console.print(f"  [red]✗[/red] {title[:60]} — download failed")
    elif status == "no_url":
        console.print(f"  [yellow]–[/yellow] {title[:60]} — no PDF available")
    else:
        console.print(f"  [cyan]↓[/cyan] {title[:60]}")


def show_suggestions(terms: list) -> None:
    """Display related search suggestions in a panel."""
    if not terms:
        return

    lines = []
    for item in terms:
        if isinstance(item, dict):
            query = item.get("query", "")
            reason = item.get("reason", "")
            if reason:
                lines.append(f"  [cyan]•[/cyan] [bold]{query}[/bold]\n    [dim]{reason}[/dim]")
            else:
                lines.append(f"  [cyan]•[/cyan] {query}")
        else:
            lines.append(f"  [cyan]•[/cyan] {item}")

    panel = Panel(
        "\n".join(lines),
        title="[bold]💡 Scholar's Suggestions[/bold]",
        border_style="bright_blue",
        padding=(1, 2),
    )
    console.print(panel)
    console.print()


def show_thought_process(thought: str, keywords: list[str] | None = None,
                         sources: list[str] | None = None) -> None:
    """Display Scholar's thought process analysis in a styled panel."""
    if not thought:
        return

    content = f"[white]{thought}[/white]"

    if keywords:
        content += f"\n\n  [bold]Keywords:[/bold] [cyan]{', '.join(keywords)}[/cyan]"

    if sources:
        source_icons = {
            "arxiv": "📄 arXiv",
            "semantic_scholar": "🔬 Semantic Scholar",
            "pubmed": "🏥 PubMed",
            "core": "📚 CORE",
            "openalex": "🌐 OpenAlex",
            "google_scholar": "🎓 Google Scholar",
        }
        source_list = ", ".join(source_icons.get(s, s) for s in sources)
        content += f"\n  [bold]Searching:[/bold] {source_list}"

    panel = Panel(
        content,
        title="[bold]🧠 Scholar's Analysis[/bold]",
        border_style="bright_magenta",
        padding=(1, 2),
    )
    console.print(panel)
    console.print()


def show_downloads_table(downloads: list[dict]) -> None:
    """Display download history as a rich table."""
    if not downloads:
        console.print("\n  [dim]No papers downloaded yet. Run a search to get started![/dim]\n")
        return

    table = Table(
        title="\n📥 Your Paper Library",
        show_header=True,
        header_style="bold magenta",
        border_style="bright_blue",
        show_lines=True,
        padding=(0, 1),
    )

    table.add_column("#", style="bold", width=4, justify="center")
    table.add_column("Title", style="white", min_width=30, max_width=50)
    table.add_column("Authors", style="dim", max_width=20)
    table.add_column("Year", style="cyan", width=6, justify="center")
    table.add_column("Source", style="blue", width=12)
    table.add_column("Downloaded", style="dim", width=12)
    table.add_column("Score", width=7, justify="center")

    for i, dl in enumerate(downloads, 1):
        score = dl.get("relevance_score", 0)
        if score >= 75:
            score_text = Text(str(score), style="score.high")
        elif score >= 50:
            score_text = Text(str(score), style="score.medium")
        else:
            score_text = Text(str(score), style="score.low")

        title = (dl.get("title", "") or "")[:70]
        authors = (dl.get("authors", "") or "")
        if len(authors) > 30:
            authors = authors[:27] + "..."

        download_date = (dl.get("download_date", "") or "")[:10]
        source_display = (dl.get("source", "") or "").replace("_", " ").title()

        table.add_row(
            str(i),
            title,
            authors,
            str(dl.get("year", "N/A")),
            source_display,
            download_date,
            score_text,
        )

    console.print(table)
    total = len(downloads)
    console.print(f"\n  [dim]📚 Total papers in library: {total}[/dim]\n")
    console.print()


def prompt_selection(count: int) -> list[int] | str:
    """
    Ask user to select papers to download.

    Returns:
    - "all" to download all
    - "none" to cancel
    - A list of 1-indexed paper numbers
    """
    console.print(
        f"[bold]Select papers to download (1-{count}):[/bold]"
    )
    console.print(
        "  [dim]Enter 'all' to download all, comma-separated numbers (e.g. 1,3,5), or 'none' to cancel[/dim]"
    )

    selection = Prompt.ask("  Your choice", default="none")
    selection = selection.strip().lower()

    if selection == "all":
        return "all"
    elif selection in ("none", "n", "cancel", "q", "quit", ""):
        return "none"
    else:
        try:
            numbers = [int(x.strip()) for x in selection.split(",") if x.strip()]
            # Validate range
            valid = [n for n in numbers if 1 <= n <= count]
            if not valid:
                console.print("[yellow]No valid selections. Cancelling.[/yellow]")
                return "none"
            return valid
        except ValueError:
            console.print("[yellow]Invalid input. Cancelling.[/yellow]")
            return "none"


def show_history_table(sessions: list[dict[str, Any]]) -> None:
    """Display search history as a rich table."""
    if not sessions:
        console.print("\n[dim]No search history found.[/dim]\n")
        return

    table = Table(
        title="\n📋 Search History",
        show_header=True,
        header_style="bold magenta",
        border_style="bright_blue",
    )

    table.add_column("Session ID", style="dim", width=12)
    table.add_column("Query", style="white", min_width=30)
    table.add_column("Results", style="cyan", width=9, justify="center")
    table.add_column("Downloads", style="green", width=11, justify="center")
    table.add_column("Timestamp", style="dim", width=20)

    for session in sessions:
        sid = session["id"][:8] + "..."
        table.add_row(
            sid,
            session.get("query", "N/A"),
            str(session.get("result_count", 0)),
            str(session.get("download_count", 0)),
            session.get("timestamp", "N/A")[:19],
        )

    console.print(table)
    console.print()


def show_download_summary(downloaded: int, failed: int, no_url: int, output_dir: str) -> None:
    """Show a final download summary."""
    summary_parts = []
    if downloaded > 0:
        summary_parts.append(f"[green]✓ {downloaded} downloaded[/green]")
    if failed > 0:
        summary_parts.append(f"[red]✗ {failed} failed[/red]")
    if no_url > 0:
        summary_parts.append(f"[yellow]– {no_url} no PDF available[/yellow]")

    summary = " │ ".join(summary_parts) if summary_parts else "[dim]No downloads[/dim]"

    panel = Panel(
        f"{summary}\n[dim]Saved to: {output_dir}[/dim]",
        title="[bold]📦 Download Summary[/bold]",
        border_style="bright_blue",
    )
    console.print(panel)
    console.print()


def show_welcome_screen() -> None:
    """Display the welcome screen with banner and interactive mode instructions."""
    show_banner()
    instructions = (
        "[bold white]Welcome to Snorlax Interactive Mode![/bold white]\n\n"
        "  [cyan]•[/cyan] Type your search query and press [bold]Enter[/bold]\n"
        "  [cyan]•[/cyan] Optionally set filters (paper type, year range, count)\n"
        "  [cyan]•[/cyan] Select papers to download from the results\n"
        "  [cyan]•[/cyan] Type [bold yellow]downloads[/bold yellow] to view your paper library\n"
        "  [cyan]•[/cyan] Type [bold yellow]history[/bold yellow] to view past searches\n"
        "  [cyan]•[/cyan] Type [bold yellow]help[/bold yellow] for all commands, [bold yellow]quit[/bold yellow] to exit\n"
    )
    panel = Panel(
        instructions,
        title="[bold]🚀 Getting Started[/bold]",
        border_style="bright_blue",
        padding=(1, 2),
    )
    console.print(panel)
    console.print()


def show_search_prompt() -> str | None:
    """
    Display a styled search bar and return the user's query.
    Returns None if the user wants to quit.
    """
    console.print("[bold bright_blue]─[/bold bright_blue]" * 60)
    query = Prompt.ask(
        "\n  [bold cyan]🔍 Search[/bold cyan]",
        default="",
    )
    query = query.strip()

    if not query:
        console.print("  [dim]Empty query — please type something to search.[/dim]\n")
        return ""
    if query.lower() in ("quit", "exit", "q"):
        return None

    console.print()
    return query


def prompt_filters() -> dict:
    """
    Ask the user for optional search filters.
    Returns a dict with keys: type, count, from_year, to_year, sources.
    All values default to None/10 if the user presses Enter.
    """
    console.print("  [dim]Set optional filters (press Enter to skip each):[/dim]\n")

    # Paper type
    paper_type = Prompt.ask(
        "    [bold]Paper type[/bold] [dim](review/research/survey/conference/preprint/any)[/dim]",
        default="any",
    ).strip().lower()
    if paper_type in ("", "any"):
        paper_type = None

    # Count
    count_str = Prompt.ask(
        "    [bold]Number of results[/bold]",
        default="10",
    ).strip()
    try:
        count = int(count_str)
        if count < 1:
            count = 10
    except ValueError:
        count = 10

    # Year range
    from_year_str = Prompt.ask(
        "    [bold]From year[/bold] [dim](e.g. 2020)[/dim]",
        default="",
    ).strip()
    try:
        from_year = int(from_year_str) if from_year_str else None
    except ValueError:
        from_year = None

    to_year_str = Prompt.ask(
        "    [bold]To year[/bold] [dim](e.g. 2025)[/dim]",
        default="",
    ).strip()
    try:
        to_year = int(to_year_str) if to_year_str else None
    except ValueError:
        to_year = None

    console.print()
    return {
        "type": paper_type,
        "count": count,
        "from_year": from_year,
        "to_year": to_year,
    }
