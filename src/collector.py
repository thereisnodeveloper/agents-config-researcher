#!/usr/bin/env python3
"""
GitHub AGENTS.md Collector

Collects all AGENTS.md files from GitHub using the Code Search API.
Uses date-sharding to work around the 1000 result limit.
"""

import json
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict

import requests
from tqdm import tqdm

logger = logging.getLogger(__name__)


@dataclass
class RepoResult:
    """A single repository result containing an AGENTS.md file."""
    repo: str
    path: str
    html_url: str
    raw_url: str


@dataclass
class CollectionResult:
    """Results from a collection run."""
    collected_at: str
    total: int
    repos: list[dict] = field(default_factory=list)


class AgentsMdCollector:
    """Collects AGENTS.md files from GitHub repositories."""

    BASE_URL = "https://api.github.com/search/code"
    DEFAULT_QUERY = "path:AGENTS.md NOT is:fork NOT is:archived"

    def __init__(self, github_token: str, rate_limit_delay: float = 6.0):
        """
        Initialize the collector.

        Args:
            github_token: GitHub personal access token
            rate_limit_delay: Seconds to wait between API calls (default 6s)
        """
        self.github_token = github_token
        self.rate_limit_delay = rate_limit_delay
        self.headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {github_token}",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        self._seen_repos: set[str] = set()
        self._results: list[RepoResult] = []

    def _search(self, query: str, page: int = 1, per_page: int = 100) -> dict:
        """
        Execute a GitHub code search query.

        Handles rate limiting automatically with exponential backoff.
        """
        params = {"q": query, "per_page": per_page, "page": page}

        response = requests.get(self.BASE_URL, headers=self.headers, params=params)

        if response.status_code == 403:
            reset_time = int(response.headers.get("X-RateLimit-Reset", 0))
            sleep_time = max(reset_time - time.time(), 60)
            logger.warning(f"Rate limited. Sleeping {sleep_time:.0f}s...")
            time.sleep(sleep_time + 1)
            return self._search(query, page, per_page)

        response.raise_for_status()
        return response.json()

    def _generate_date_ranges(self) -> list[tuple[str, str]]:
        """
        Generate date ranges for sharded collection.

        Returns overlapping date ranges to maximize coverage while
        staying under the 1000 result limit per query.
        """
        ranges = []
        today = datetime.now()

        # Weekly ranges for recent content (last 12 weeks)
        for weeks_ago in range(0, 12):
            end = today - timedelta(weeks=weeks_ago)
            start = end - timedelta(weeks=1)
            ranges.append((start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))

        # Monthly ranges for older content (3-15 months ago)
        for months_ago in range(3, 15):
            end = today - timedelta(days=30 * months_ago)
            start = end - timedelta(days=30)
            ranges.append((start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))

        # Quarterly ranges for historical content (15-60 months ago)
        for quarters_ago in range(5, 20):
            end = today - timedelta(days=90 * quarters_ago)
            start = end - timedelta(days=90)
            ranges.append((start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))

        return ranges

    def _process_items(self, items: list[dict]) -> int:
        """Process search result items, deduplicating by repo."""
        added = 0
        for item in items:
            repo = item["repository"]["full_name"]
            if repo not in self._seen_repos:
                self._seen_repos.add(repo)
                self._results.append(RepoResult(
                    repo=repo,
                    path=item["path"],
                    html_url=item["html_url"],
                    raw_url=f"https://raw.githubusercontent.com/{repo}/HEAD/{item['path']}"
                ))
                added += 1
        return added

    def collect(
        self,
        max_pages: int = 10,
        use_date_sharding: bool = True,
        progress: bool = True
    ) -> CollectionResult:
        """
        Collect all AGENTS.md files from GitHub.

        Args:
            max_pages: Maximum pages to fetch per query (default 10)
            use_date_sharding: Use date ranges to bypass 1000 result limit
            progress: Show progress bars

        Returns:
            CollectionResult with all discovered repositories
        """
        self._seen_repos.clear()
        self._results.clear()

        # Phase 1: Direct pagination
        logger.info("Phase 1: Direct pagination...")
        page_iter = range(1, max_pages + 1)
        if progress:
            page_iter = tqdm(page_iter, desc="Direct search pages")

        for page in page_iter:
            try:
                result = self._search(self.DEFAULT_QUERY, page=page, per_page=100)
                if not result.get("items"):
                    break
                self._process_items(result["items"])
                time.sleep(self.rate_limit_delay)
            except Exception as e:
                logger.error(f"Error in direct pagination: {e}")
                break

        # Phase 2: Date-sharded collection
        if use_date_sharding:
            logger.info(f"Phase 2: Date-sharded collection ({len(self._results)} so far)...")
            date_ranges = self._generate_date_ranges()
            if progress:
                date_ranges = tqdm(date_ranges, desc="Date ranges")

            for start_date, end_date in date_ranges:
                query = f"{self.DEFAULT_QUERY} created:{start_date}..{end_date}"
                for page in range(1, max_pages + 1):
                    try:
                        result = self._search(query, page=page, per_page=100)
                        if not result.get("items"):
                            break
                        self._process_items(result["items"])
                        if len(result["items"]) < 100:
                            break
                        time.sleep(self.rate_limit_delay)
                    except Exception as e:
                        logger.error(f"Error in date-sharded search: {e}")
                        break
                time.sleep(self.rate_limit_delay)

        return CollectionResult(
            collected_at=datetime.now().isoformat(),
            total=len(self._results),
            repos=[asdict(r) for r in self._results]
        )

    def save_results(
        self,
        result: CollectionResult,
        sitemap_path: Path,
        urls_path: Optional[Path] = None
    ) -> None:
        """
        Save collection results to files.

        Args:
            result: CollectionResult to save
            sitemap_path: Path for JSON sitemap file
            urls_path: Optional path for plain text URL list
        """
        with open(sitemap_path, "w") as f:
            json.dump(asdict(result), f, indent=2)
        logger.info(f"Saved sitemap to {sitemap_path}")

        if urls_path:
            with open(urls_path, "w") as f:
                for repo in result.repos:
                    f.write(f"{repo['raw_url']}\n")
            logger.info(f"Saved URLs to {urls_path}")


def main():
    """CLI entry point for standalone usage."""
    import os

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("Set GITHUB_TOKEN environment variable")

    print("=" * 60)
    print("GitHub AGENTS.md Collector")
    print("=" * 60)

    collector = AgentsMdCollector(token)
    result = collector.collect()

    collector.save_results(
        result,
        sitemap_path=Path("agents_md_sitemap.json"),
        urls_path=Path("agents_md_urls.txt")
    )

    print(f"\nDone! {result.total} repos collected")


if __name__ == "__main__":
    main()
