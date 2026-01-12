# AGENTS.md Research Application

A research tool for collecting, downloading, and analyzing AGENTS.md files from GitHub repositories. AGENTS.md files are configuration files used to provide instructions and context to AI coding agents.

## Project Structure

```
agents-config-researcher/
├── main.py                 # CLI entry point
├── src/
│   ├── __init__.py
│   ├── collector.py        # GitHub search and collection
│   ├── downloader.py       # Bulk download functionality
│   └── analyzer.py         # Content analysis and patterns
├── data/
│   ├── sitemaps/           # Collected repository sitemaps
│   │   └── sample_sitemap.json
│   └── content/            # Downloaded AGENTS.md files
├── tests/
│   └── __init__.py
├── requirements.txt
├── pyproject.toml
└── README.md
```

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd agents-config-researcher

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Or install with dev dependencies
pip install -e ".[dev]"
```

## Usage

### Quick Start

```bash
# Set your GitHub token
export GITHUB_TOKEN="ghp_your_token_here"

# Run the full pipeline
python main.py pipeline
```

### Commands

#### 1. Collect - Search GitHub for AGENTS.md files

```bash
python main.py collect --token ghp_xxx

# Options:
#   --output-dir, -o    Output directory (default: data/sitemaps)
#   --max-pages         Max pages per query (default: 10)
#   --delay             Delay between API calls (default: 6.0s)
#   --no-sharding       Disable date sharding
```

#### 2. Download - Bulk download AGENTS.md content

```bash
# From sitemap JSON
python main.py download data/sitemaps/sample_sitemap.json

# From URL list
python main.py download agents_md_urls.txt

# Options:
#   --output-dir, -o    Output directory (default: data/content)
#   --workers, -w       Concurrent workers (default: 10)
#   --timeout           Request timeout (default: 30s)
```

#### 3. Analyze - Extract patterns and statistics

```bash
python main.py analyze data/content/

# Options:
#   --output, -o        Export results to JSON file
```

#### 4. Pipeline - Run full collection workflow

```bash
python main.py pipeline --token ghp_xxx

# Options:
#   --data-dir, -d      Base data directory (default: data)
#   --workers, -w       Download workers (default: 10)
```

### Sample Data

The repository includes a sample sitemap with 102 repositories:

```bash
# Download from sample data
python main.py download data/sitemaps/sample_sitemap.json
```

## API Reference

### AgentsMdCollector

```python
from src import AgentsMdCollector

collector = AgentsMdCollector(github_token="ghp_xxx")
result = collector.collect(max_pages=10, use_date_sharding=True)
collector.save_results(result, Path("sitemap.json"))
```

### AgentsMdDownloader

```python
from src import AgentsMdDownloader

downloader = AgentsMdDownloader(output_dir=Path("content"))
successful, failed = downloader.download_from_sitemap(
    Path("sitemap.json"),
    workers=10
)
```

### AgentsMdAnalyzer

```python
from src import AgentsMdAnalyzer

analyzer = AgentsMdAnalyzer(Path("content"))
analyzer.load_documents()
result = analyzer.analyze()
print(analyzer.generate_report(result))
```

## GitHub Token

Get a personal access token from https://github.com/settings/tokens

No special permissions are required for searching public repositories.

## Rate Limiting

The GitHub Code Search API has strict rate limits:
- 10 requests per minute for unauthenticated requests
- 30 requests per minute for authenticated requests

The collector automatically handles rate limiting with exponential backoff.

## Architecture

### Collection Strategy

The collector uses a two-phase approach to work around GitHub's 1000 result limit:

1. **Direct Pagination**: Fetches the first 1000 results directly
2. **Date Sharding**: Splits queries by creation date to access more results

### Analysis Patterns

The analyzer identifies common patterns in AGENTS.md files:
- Heading structure and frequency
- Agent instruction patterns (e.g., "you are", "always", "never")
- Code blocks and links
- Word count and document statistics

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black src/ tests/ main.py

# Lint
ruff check src/ tests/ main.py

# Type check
mypy src/ main.py
```

## License

MIT
