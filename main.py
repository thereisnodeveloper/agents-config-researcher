#!/usr/bin/env python3
"""
AGENTS.md Research Application

CLI tool for collecting, downloading, and analyzing AGENTS.md files
from GitHub repositories.

Usage:
    python main.py collect --token <github_token>
    python main.py download data/sitemaps/sample_sitemap.json
    python main.py analyze data/content/
    python main.py pipeline --token <github_token>
"""

import os
import sys
import argparse
import logging
from pathlib import Path

from src.collector import AgentsMdCollector
from src.downloader import AgentsMdDownloader
from src.analyzer import AgentsMdAnalyzer


def setup_logging(verbose: bool = False) -> None:
    """Configure logging for the application."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def cmd_collect(args: argparse.Namespace) -> int:
    """Run the collection command."""
    token = args.token or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Error: GitHub token required. Use --token or set GITHUB_TOKEN env var.")
        return 1

    print("=" * 60)
    print("AGENTS.md Collector")
    print("=" * 60)

    collector = AgentsMdCollector(
        github_token=token,
        rate_limit_delay=args.delay
    )

    result = collector.collect(
        max_pages=args.max_pages,
        use_date_sharding=not args.no_sharding,
        progress=not args.quiet
    )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sitemap_path = output_dir / "agents_md_sitemap.json"
    urls_path = output_dir / "agents_md_urls.txt"

    collector.save_results(result, sitemap_path, urls_path)

    print(f"\nCollected {result.total} repositories")
    print(f"Sitemap: {sitemap_path}")
    print(f"URLs: {urls_path}")

    return 0


def cmd_download(args: argparse.Namespace) -> int:
    """Run the download command."""
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}")
        return 1

    print("=" * 60)
    print("AGENTS.md Downloader")
    print("=" * 60)

    downloader = AgentsMdDownloader(
        output_dir=Path(args.output_dir),
        timeout=args.timeout
    )

    if input_path.suffix == ".json":
        successful, failed = downloader.download_from_sitemap(
            input_path,
            workers=args.workers,
            progress=not args.quiet
        )
    else:
        successful, failed = downloader.download_from_url_file(
            input_path,
            workers=args.workers,
            progress=not args.quiet
        )

    print(f"\nDownloaded: {len(successful)}/{len(successful) + len(failed)}")

    if failed:
        failed_path = Path(args.output_dir) / "failed_downloads.txt"
        downloader.save_failed(failed, failed_path)
        print(f"Failed downloads logged to: {failed_path}")

    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """Run the analysis command."""
    content_dir = Path(args.content_dir)
    if not content_dir.exists():
        print(f"Error: Content directory not found: {content_dir}")
        return 1

    print("=" * 60)
    print("AGENTS.md Analyzer")
    print("=" * 60)

    analyzer = AgentsMdAnalyzer(content_dir)
    num_docs = analyzer.load_documents()

    if num_docs == 0:
        print("No documents found to analyze.")
        return 1

    result = analyzer.analyze()
    print(analyzer.generate_report(result))

    if args.output:
        analyzer.export_analysis(result, Path(args.output))
        print(f"\nAnalysis exported to: {args.output}")

    return 0


def cmd_pipeline(args: argparse.Namespace) -> int:
    """Run the full pipeline: collect -> download -> analyze."""
    token = args.token or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Error: GitHub token required. Use --token or set GITHUB_TOKEN env var.")
        return 1

    data_dir = Path(args.data_dir)
    sitemaps_dir = data_dir / "sitemaps"
    content_dir = data_dir / "content"

    sitemaps_dir.mkdir(parents=True, exist_ok=True)
    content_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Collect
    print("\n" + "=" * 60)
    print("Step 1: Collecting AGENTS.md repositories")
    print("=" * 60)

    collector = AgentsMdCollector(github_token=token)
    collection_result = collector.collect(progress=not args.quiet)

    sitemap_path = sitemaps_dir / "agents_md_sitemap.json"
    collector.save_results(collection_result, sitemap_path)
    print(f"Collected {collection_result.total} repositories")

    # Step 2: Download
    print("\n" + "=" * 60)
    print("Step 2: Downloading AGENTS.md files")
    print("=" * 60)

    downloader = AgentsMdDownloader(output_dir=content_dir)
    successful, failed = downloader.download_from_sitemap(
        sitemap_path,
        workers=args.workers,
        progress=not args.quiet
    )
    print(f"Downloaded {len(successful)} files")

    # Step 3: Analyze
    print("\n" + "=" * 60)
    print("Step 3: Analyzing content")
    print("=" * 60)

    analyzer = AgentsMdAnalyzer(content_dir)
    analyzer.load_documents()
    analysis_result = analyzer.analyze()
    print(analyzer.generate_report(analysis_result))

    analysis_path = data_dir / "analysis_results.json"
    analyzer.export_analysis(analysis_result, analysis_path)
    print(f"\nAnalysis saved to: {analysis_path}")

    return 0


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="AGENTS.md Research Application",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Collect repositories from GitHub
  python main.py collect --token ghp_xxx

  # Download from existing sitemap
  python main.py download data/sitemaps/sample_sitemap.json

  # Analyze downloaded content
  python main.py analyze data/content/

  # Run full pipeline
  python main.py pipeline --token ghp_xxx
        """
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Disable progress bars"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Collect command
    collect_parser = subparsers.add_parser(
        "collect",
        help="Collect AGENTS.md repositories from GitHub"
    )
    collect_parser.add_argument(
        "--token", "-t",
        help="GitHub personal access token (or set GITHUB_TOKEN env var)"
    )
    collect_parser.add_argument(
        "--output-dir", "-o",
        default="data/sitemaps",
        help="Output directory for sitemap files"
    )
    collect_parser.add_argument(
        "--max-pages",
        type=int,
        default=10,
        help="Maximum pages per query"
    )
    collect_parser.add_argument(
        "--delay",
        type=float,
        default=6.0,
        help="Delay between API calls in seconds"
    )
    collect_parser.add_argument(
        "--no-sharding",
        action="store_true",
        help="Disable date sharding (faster but may miss results)"
    )

    # Download command
    download_parser = subparsers.add_parser(
        "download",
        help="Download AGENTS.md files from URLs"
    )
    download_parser.add_argument(
        "input",
        help="Input file (sitemap JSON or URL list)"
    )
    download_parser.add_argument(
        "--output-dir", "-o",
        default="data/content",
        help="Output directory for downloaded files"
    )
    download_parser.add_argument(
        "--workers", "-w",
        type=int,
        default=10,
        help="Number of download workers"
    )
    download_parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout in seconds"
    )

    # Analyze command
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze downloaded AGENTS.md content"
    )
    analyze_parser.add_argument(
        "content_dir",
        help="Directory containing downloaded files"
    )
    analyze_parser.add_argument(
        "--output", "-o",
        help="Output JSON file for analysis results"
    )

    # Pipeline command
    pipeline_parser = subparsers.add_parser(
        "pipeline",
        help="Run full pipeline: collect -> download -> analyze"
    )
    pipeline_parser.add_argument(
        "--token", "-t",
        help="GitHub personal access token (or set GITHUB_TOKEN env var)"
    )
    pipeline_parser.add_argument(
        "--data-dir", "-d",
        default="data",
        help="Base data directory"
    )
    pipeline_parser.add_argument(
        "--workers", "-w",
        type=int,
        default=10,
        help="Number of download workers"
    )

    args = parser.parse_args()
    setup_logging(args.verbose)

    if not args.command:
        parser.print_help()
        return 0

    commands = {
        "collect": cmd_collect,
        "download": cmd_download,
        "analyze": cmd_analyze,
        "pipeline": cmd_pipeline,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
