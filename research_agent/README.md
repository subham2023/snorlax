# 😴 Snorlax

### AI-powered CLI that searches, ranks, and downloads research papers — all from your terminal.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Snorlax is an intelligent command-line tool that understands your research needs in plain English. It searches **6 academic databases** simultaneously, uses AI to **rank results by relevance**, and downloads open-access PDFs directly to your machine.

---

## ✨ Why Snorlax?

| Feature | What it does |
|---|---|
| 🧠 **AI-Powered Understanding** | Describe your topic naturally — Scholar (our AI brain) interprets your intent, suggests the right paper types, and explains its search strategy |
| 🔍 **6 Academic Sources** | Searches arXiv, Semantic Scholar, PubMed, CORE, OpenAlex, and Google Scholar concurrently |
| 📊 **Smart Ranking** | Each paper is scored 0–100 with an explanation of why it's relevant to your specific query |
| 📥 **One-Click Downloads** | Resolves and downloads open-access PDFs via Unpaywall, CORE, and direct links |
| 🗂️ **Paper Library** | Track every paper you've downloaded with a built-in SQLite-backed library |
| 🎨 **Beautiful Terminal UI** | Rich tables, color-coded scores, progress spinners, and styled panels |
| 🔄 **Search History** | Review and re-run past searches anytime |

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/your-username/snorlax.git
cd snorlax/research_agent
pip install -e .
```

### 2. Set Your API Key

Get a free API key from [OpenRouter](https://openrouter.ai/) and create a `.env` file:

```bash
cp .env.example .env
```

Edit `.env` and add your key:

```env
OPENROUTER_API_KEY=sk-or-v1-your-key-here
CORE_API_KEY=your_core_key            # optional — enables CORE source
UNPAYWALL_EMAIL=you@example.com       # optional — improves PDF resolution
```

### 3. Launch

```bash
python -m main
```

That's it! You'll get an interactive search prompt. Type any research topic and hit Enter.

---

## 🎯 Interactive Mode (Default)

Just run `python -m main` and you'll enter the interactive search loop:

```
      ╭━━━━━━━━╮
      ┃ ╰ ‿ ╯  ┃       ╔═╗┌┐┌┌─┐┬─┐┬  ┌─┐─┐ ┬
      ┃  ━━━━  ┃       ╚═╗││││ │├┬┘│  ├─┤┌┴┬┘
   ╭━━┻━━━━━━━━┻━━╮    ╚═╝┘└┘└─┘┴└─┴─┘┴ ┴┴ └─
   ┃  ╭──╮  ╭──╮  ┃
   ┃  ╰──╯  ╰──╯  ┃
   ╰━━━━━━━━━━━━━━━╯    z z Z Z . . .

  AI-Powered Research Paper Discovery Engine

  🔍 Search: deep learning for medical imaging

  ┌─────────────────────── 🧠 Scholar's Analysis ────────────────────────┐
  │ This query targets the intersection of deep learning and medical     │
  │ imaging — likely a researcher or student looking for review papers   │
  │ or recent methods. I'll focus on CNNs, transformers, and            │
  │ segmentation/classification tasks in radiology and pathology.       │
  │                                                                     │
  │ Keywords: deep learning, medical imaging, CNN, radiology, diagnosis │
  │ Searching: 📄 arXiv, 🔬 Semantic Scholar, 🏥 PubMed, ...          │
  └─────────────────────────────────────────────────────────────────────┘

  ✓ arxiv: 10 papers
  ✓ semantic_scholar: 8 papers
  ✓ pubmed: 7 papers
  ✓ openalex: 10 papers

  After deduplication: 28 unique papers

  ┌──────────────────────── 📚 Search Results ──────────────────────────┐
  │ # │ Title                        │ Year │ Source  │ Score │ OA      │
  │ 1 │ Deep Learning in Medical...  │ 2024 │ arXiv   │  95   │ ✓       │
  │ 2 │ CNN-Based Diagnosis for...   │ 2023 │ PubMed  │  91   │ ✓       │
  │ ...                                                                 │
  └─────────────────────────────────────────────────────────────────────┘

  Select papers to download (1-10): all

  ✓ Deep Learning in Medical Imaging...
  ✓ CNN-Based Diagnosis for Chest X-rays...
  ✗ Transformer Models for... — no PDF available

  ┌──────────────── 📦 Download Summary ────────────────┐
  │ ✓ 8 downloaded │ ✗ 1 failed │ – 1 no PDF available  │
  │ Saved to: ~/research_papers/deep_learning_medical   │
  └─────────────────────────────────────────────────────┘
```

### Interactive Commands

| Command | Description |
|---|---|
| *any search query* | Search for papers on that topic |
| `downloads` / `library` | View your downloaded paper library |
| `history` / `sessions` | View past search sessions |
| `help` | Show all available commands |
| `quit` / `exit` | Leave Snorlax |

---

## 📖 CLI Mode

You can also use traditional CLI commands:

```bash
# Direct search with filters
python -m main search "transformer models for NLP" \
  --type review \
  --count 15 \
  --from-year 2020 \
  --sources arxiv,semantic_scholar

# Auto-download all results
python -m main search "CRISPR gene editing" --auto-download

# Custom output directory
python -m main search "climate change models" --output-dir ~/my_papers

# View search history
python -m main history

# Re-run a previous search
python -m main rerun <session_id>

# Open config file
python -m main config

# Clear all history
python -m main clear-db
```

### Search Options

| Option | Short | Description |
|---|---|---|
| `--type` | `-t` | `review`, `research`, `survey`, `conference`, `preprint`, `meta-analysis`, `any` |
| `--count` | `-c` | Number of results (default: 10) |
| `--from-year` | `-f` | Start year filter |
| `--to-year` | `-y` | End year filter |
| `--sources` | `-s` | Comma-separated sources: `arxiv,semantic_scholar,pubmed,core,openalex,google_scholar` |
| `--auto-download` | `-a` | Download all without prompting |
| `--output-dir` | `-o` | Custom output directory |

---

## ⚙️ Configuration

Config is stored at `~/.research_agent/config.toml` (auto-created on first run):

```toml
openrouter_api_key = ""              # Required
openrouter_model = "google/gemini-2.0-flash-001"
core_api_key = ""                    # Optional
unpaywall_email = ""                 # Optional
default_output_dir = "~/research_papers"
default_count = 10
sci_hub_fallback = false
preferred_sources = "all"
max_concurrent_downloads = 3
```

Edit it directly or run `python -m main config` to open in your editor.

---

## 🏗️ Architecture

```
research_agent/
├── main.py                    # CLI entry point + interactive mode
├── pyproject.toml             # Package config
├── .env.example               # Template for API keys
│
├── agent/                     # 🧠 AI Brain
│   ├── gemini_brain.py        # LLM integration via OpenRouter (Scholar persona)
│   ├── query_planner.py       # Source-specific query builder
│   ├── deduplicator.py        # DOI + fuzzy title deduplication
│   └── scrapers/              # 🔍 Academic Source Scrapers
│       ├── arxiv_scraper.py   # arXiv API
│       ├── semantic_scholar.py # Semantic Scholar API
│       ├── pubmed.py          # PubMed E-utilities
│       ├── core_ac.py         # CORE.ac.uk API
│       ├── openalex.py        # OpenAlex API
│       ├── google_scholar.py  # scholarly fallback
│       └── unpaywall.py       # Unpaywall OA resolver
│
├── downloader/                # 📥 PDF Download Engine
│   ├── pdf_downloader.py      # Streaming download with progress
│   └── resolver.py            # PDF URL resolution chain
│
├── storage/                   # 💾 Data Layer
│   ├── config.py              # TOML config management
│   └── db.py                  # SQLite session + download tracking
│
└── ui/                        # 🎨 Terminal UI
    └── display.py             # Rich-powered tables, panels, prompts
```

### How It Works

```
User Query → 🧠 LLM Intent Parsing → 🔍 6 Concurrent Scrapers
                                              ↓
                         📊 Deduplication + LLM Ranking
                                              ↓
                         📋 Results Table + Download Prompt
                                              ↓
                         📥 PDF Resolution + Batch Download
                                              ↓
                         💾 SQLite Logging + Library Tracking
```

---

## 📋 Requirements

- **Python 3.11+**
- **OpenRouter API key** (free tier available at [openrouter.ai](https://openrouter.ai/))
- Internet connection for API calls and paper downloads

### Dependencies

```
typer[all]     # CLI framework
rich           # Terminal UI
httpx          # HTTP client
requests       # HTTP requests
beautifulsoup4 # HTML parsing
feedparser     # RSS/Atom parsing
scholarly      # Google Scholar
python-dotenv  # Environment variables
toml           # Config parsing
```

All dependencies are installed automatically with `pip install -e .`

---

## 🤝 Contributing

Contributions are welcome! Here's how:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "Add my feature"`
4. Push to the branch: `git push origin feature/my-feature`
5. Open a Pull Request

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built with ❤️ for researchers everywhere.
</p>
