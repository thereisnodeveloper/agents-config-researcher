#!/usr/bin/env python3
"""
Bulk Download AGENTS.md Files

Downloads AGENTS.md files from raw GitHub URLs with concurrent workers.
"""

import json
import logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Optional

import requests
from tqdm import tqdm

logger = logging.getLogger(__name__)


@dataclass
class DownloadResult:
    """Result of a download attempt."""
    success: bool
    url: str
    filepath: Optional[Path] = None
    error: Optional[str] = None


class AgentsMdDownloader:
    """Downloads AGENTS.md files from GitHub repositories."""

    def __init__(self, output_dir: Path, timeout: float = 30.0):
        """
        Initialize the downloader.

        Args:
            output_dir: Directory to save downloaded files
            timeout: Request timeout in seconds
        """
        self.output_dir = Path(output_dir)
        self.timeout = timeout
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _url_to_filepath(self, url: str) -> Path:
        """Convert a raw GitHub URL to a local filepath."""
        # Format: https://raw.githubusercontent.com/owner/repo/HEAD/path/to/AGENTS.md
        parts = url.replace("https://raw.githubusercontent.com/", "").split("/")
        repo = f"{parts[0]}_{parts[1]}"
        filename = "_".join(parts[3:])  # Skip owner, repo, branch
        return self.output_dir / f"{repo}___{filename}"

    def _download_single(self, url: str) -> DownloadResult:
        """Download a single file."""
        try:
            response = requests.get(url, timeout=self.timeout)
            if response.status_code == 200:
                filepath = self._url_to_filepath(url)
                filepath.write_text(response.text, encoding="utf-8")
                return DownloadResult(success=True, url=url, filepath=filepath)
            else:
                return DownloadResult(
                    success=False,
                    url=url,
                    error=f"HTTP {response.status_code}"
                )
        except requests.exceptions.Timeout:
            return DownloadResult(success=False, url=url, error="Timeout")
        except Exception as e:
            return DownloadResult(success=False, url=url, error=str(e))

    def download_from_urls(
        self,
        urls: list[str],
        workers: int = 10,
        progress: bool = True
    ) -> tuple[list[DownloadResult], list[DownloadResult]]:
        """
        Download files from a list of URLs.

        Args:
            urls: List of raw GitHub URLs
            workers: Number of concurrent download workers
            progress: Show progress bar

        Returns:
            Tuple of (successful_results, failed_results)
        """
        successful = []
        failed = []

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(self._download_single, url): url
                for url in urls
            }

            future_iter = as_completed(futures)
            if progress:
                future_iter = tqdm(future_iter, total=len(urls), desc="Downloading")

            for future in future_iter:
                result = future.result()
                if result.success:
                    successful.append(result)
                else:
                    failed.append(result)

        return successful, failed

    def download_from_sitemap(
        self,
        sitemap_path: Path,
        workers: int = 10,
        progress: bool = True
    ) -> tuple[list[DownloadResult], list[DownloadResult]]:
        """
        Download files from a sitemap JSON file.

        Args:
            sitemap_path: Path to sitemap JSON
            workers: Number of concurrent download workers
            progress: Show progress bar

        Returns:
            Tuple of (successful_results, failed_results)
        """
        with open(sitemap_path) as f:
            data = json.load(f)

        urls = [repo["raw_url"] for repo in data.get("repos", [])]
        return self.download_from_urls(urls, workers=workers, progress=progress)

    def download_from_url_file(
        self,
        url_file: Path,
        workers: int = 10,
        progress: bool = True
    ) -> tuple[list[DownloadResult], list[DownloadResult]]:
        """
        Download files from a text file with one URL per line.

        Args:
            url_file: Path to text file with URLs
            workers: Number of concurrent download workers
            progress: Show progress bar

        Returns:
            Tuple of (successful_results, failed_results)
        """
        urls = [
            line.strip()
            for line in url_file.read_text().splitlines()
            if line.strip()
        ]
        return self.download_from_urls(urls, workers=workers, progress=progress)

    @staticmethod
    def save_failed(failed: list[DownloadResult], output_path: Path) -> None:
        """Save failed downloads to a file for retry."""
        with open(output_path, "w") as f:
            for result in failed:
                f.write(f"{result.url}: {result.error}\n")
        logger.info(f"Saved {len(failed)} failed downloads to {output_path}")


def main():
    """CLI entry point for standalone usage."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Download AGENTS.md files")
    parser.add_argument("input", help="URL file or sitemap JSON")
    parser.add_argument(
        "output_dir",
        nargs="?",
        default="agents_md_content",
        help="Output directory"
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=10,
        help="Number of download workers"
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    downloader = AgentsMdDownloader(Path(args.output_dir))

    if input_path.suffix == ".json":
        successful, failed = downloader.download_from_sitemap(
            input_path, workers=args.workers
        )
    else:
        successful, failed = downloader.download_from_url_file(
            input_path, workers=args.workers
        )

    print(f"\nDownloaded: {len(successful)}/{len(successful) + len(failed)}")

    if failed:
        downloader.save_failed(failed, Path("failed_downloads.txt"))


if __name__ == "__main__":
    main()
