#!/usr/bin/env python3
"""
AGENTS.md Content Analyzer

Parses and analyzes downloaded AGENTS.md files to extract patterns,
common sections, and statistics.
"""

import re
import json
import logging
from pathlib import Path
from collections import Counter
from dataclasses import dataclass, field, asdict
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class AgentsMdDocument:
    """Parsed AGENTS.md document."""
    repo: str
    path: Path
    raw_content: str
    headings: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)
    word_count: int = 0
    line_count: int = 0
    code_blocks: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Aggregated analysis results."""
    total_documents: int = 0
    total_words: int = 0
    avg_word_count: float = 0.0
    heading_frequency: dict[str, int] = field(default_factory=dict)
    common_patterns: list[str] = field(default_factory=list)
    documents: list[dict] = field(default_factory=list)


class AgentsMdAnalyzer:
    """Analyzes AGENTS.md file content for patterns and insights."""

    # Common headings to look for in AGENTS.md files
    KNOWN_HEADINGS = [
        "overview", "description", "purpose", "goals",
        "agents", "roles", "capabilities", "skills",
        "instructions", "guidelines", "rules", "constraints",
        "tools", "functions", "actions", "commands",
        "context", "background", "knowledge",
        "examples", "usage", "getting started",
        "configuration", "settings", "options",
        "architecture", "structure", "design",
    ]

    # Patterns that indicate agent-related content
    AGENT_PATTERNS = [
        r"(?i)\bagent\s+should\b",
        r"(?i)\bwhen\s+asked\s+to\b",
        r"(?i)\byou\s+are\s+(a|an)\b",
        r"(?i)\byour\s+role\s+is\b",
        r"(?i)\brespond\s+with\b",
        r"(?i)\balways\s+(use|follow|remember)\b",
        r"(?i)\bnever\s+(use|do|make)\b",
        r"(?i)\bprefer\s+to\b",
        r"(?i)\bavoid\b",
    ]

    def __init__(self, content_dir: Optional[Path] = None):
        """
        Initialize the analyzer.

        Args:
            content_dir: Directory containing downloaded AGENTS.md files
        """
        self.content_dir = Path(content_dir) if content_dir else None
        self._documents: list[AgentsMdDocument] = []

    def _parse_document(self, filepath: Path) -> AgentsMdDocument:
        """Parse a single AGENTS.md file."""
        content = filepath.read_text(encoding="utf-8", errors="ignore")

        # Extract repo name from filename (format: owner_repo___filename)
        filename = filepath.stem
        repo = filename.split("___")[0].replace("_", "/", 1)

        # Extract headings
        heading_pattern = r"^(#{1,6})\s+(.+)$"
        headings = re.findall(heading_pattern, content, re.MULTILINE)
        heading_texts = [h[1].strip() for h in headings]

        # Extract sections (content under each heading)
        sections = {}
        section_pattern = r"^(#{1,6})\s+(.+)$"
        parts = re.split(section_pattern, content, flags=re.MULTILINE)

        i = 1
        while i < len(parts) - 2:
            level = parts[i]
            title = parts[i + 1].strip()
            # Content goes until next heading or end
            section_content = parts[i + 2] if i + 2 < len(parts) else ""
            sections[title.lower()] = section_content.strip()
            i += 3

        # Extract code blocks
        code_block_pattern = r"```[\w]*\n(.*?)```"
        code_blocks = re.findall(code_block_pattern, content, re.DOTALL)

        # Extract links
        link_pattern = r"\[([^\]]+)\]\(([^)]+)\)"
        links = [url for _, url in re.findall(link_pattern, content)]

        return AgentsMdDocument(
            repo=repo,
            path=filepath,
            raw_content=content,
            headings=heading_texts,
            sections=sections,
            word_count=len(content.split()),
            line_count=len(content.splitlines()),
            code_blocks=code_blocks,
            links=links,
        )

    def _find_patterns(self, content: str) -> list[str]:
        """Find known agent-related patterns in content."""
        found = []
        for pattern in self.AGENT_PATTERNS:
            if re.search(pattern, content):
                found.append(pattern)
        return found

    def load_documents(self, content_dir: Optional[Path] = None) -> int:
        """
        Load and parse all AGENTS.md files from directory.

        Args:
            content_dir: Directory to load from (uses instance default if not provided)

        Returns:
            Number of documents loaded
        """
        directory = Path(content_dir) if content_dir else self.content_dir
        if not directory:
            raise ValueError("No content directory specified")

        self._documents.clear()

        for filepath in directory.glob("*"):
            if filepath.is_file():
                try:
                    doc = self._parse_document(filepath)
                    self._documents.append(doc)
                except Exception as e:
                    logger.warning(f"Failed to parse {filepath}: {e}")

        logger.info(f"Loaded {len(self._documents)} documents")
        return len(self._documents)

    def analyze(self) -> AnalysisResult:
        """
        Analyze all loaded documents.

        Returns:
            AnalysisResult with aggregated statistics and patterns
        """
        if not self._documents:
            return AnalysisResult()

        # Aggregate statistics
        total_words = sum(d.word_count for d in self._documents)
        avg_words = total_words / len(self._documents)

        # Count heading frequency (normalized to lowercase)
        heading_counter: Counter[str] = Counter()
        for doc in self._documents:
            for heading in doc.headings:
                heading_counter[heading.lower()] += 1

        # Find common patterns across documents
        pattern_counter: Counter[str] = Counter()
        for doc in self._documents:
            patterns = self._find_patterns(doc.raw_content)
            pattern_counter.update(patterns)

        return AnalysisResult(
            total_documents=len(self._documents),
            total_words=total_words,
            avg_word_count=avg_words,
            heading_frequency=dict(heading_counter.most_common(50)),
            common_patterns=[p for p, _ in pattern_counter.most_common(20)],
            documents=[
                {
                    "repo": d.repo,
                    "word_count": d.word_count,
                    "line_count": d.line_count,
                    "headings": d.headings,
                    "num_code_blocks": len(d.code_blocks),
                    "num_links": len(d.links),
                }
                for d in self._documents
            ]
        )

    def get_documents_by_pattern(self, pattern: str) -> list[AgentsMdDocument]:
        """Find all documents matching a regex pattern."""
        regex = re.compile(pattern, re.IGNORECASE)
        return [d for d in self._documents if regex.search(d.raw_content)]

    def get_documents_with_heading(self, heading: str) -> list[AgentsMdDocument]:
        """Find all documents containing a specific heading."""
        heading_lower = heading.lower()
        return [
            d for d in self._documents
            if any(heading_lower in h.lower() for h in d.headings)
        ]

    def export_analysis(self, result: AnalysisResult, output_path: Path) -> None:
        """Export analysis results to JSON."""
        with open(output_path, "w") as f:
            json.dump(asdict(result), f, indent=2, default=str)
        logger.info(f"Exported analysis to {output_path}")

    def generate_report(self, result: AnalysisResult) -> str:
        """Generate a human-readable report."""
        lines = [
            "=" * 60,
            "AGENTS.md Analysis Report",
            "=" * 60,
            "",
            f"Total Documents: {result.total_documents}",
            f"Total Words: {result.total_words:,}",
            f"Average Words per Document: {result.avg_word_count:.1f}",
            "",
            "Top Headings:",
            "-" * 40,
        ]

        for heading, count in list(result.heading_frequency.items())[:15]:
            lines.append(f"  {heading}: {count}")

        lines.extend([
            "",
            "Common Patterns Found:",
            "-" * 40,
        ])

        for pattern in result.common_patterns[:10]:
            lines.append(f"  {pattern}")

        lines.append("")
        lines.append("=" * 60)

        return "\n".join(lines)


def main():
    """CLI entry point for standalone usage."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Analyze AGENTS.md files")
    parser.add_argument("content_dir", help="Directory with downloaded files")
    parser.add_argument(
        "--output", "-o",
        help="Output JSON file for analysis results"
    )
    args = parser.parse_args()

    analyzer = AgentsMdAnalyzer(Path(args.content_dir))
    analyzer.load_documents()

    result = analyzer.analyze()
    print(analyzer.generate_report(result))

    if args.output:
        analyzer.export_analysis(result, Path(args.output))


if __name__ == "__main__":
    main()
