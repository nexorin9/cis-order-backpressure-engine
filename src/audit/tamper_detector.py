"""Detect tampering in HMAC-signed audit chains."""
import logging
from pathlib import Path
from typing import Optional

from .verify import ChainVerifier

logger = logging.getLogger(__name__)


class TamperDetector:
    """Detect tampering in audit log chains.

    Monitors audit log files and detects:
    - Signature mismatches
    - Missing entries
    - Modified content
    """

    def __init__(self, secret_key: bytes, log_dir: Path, chain_file: Optional[Path] = None):
        self.secret_key = secret_key
        self.log_dir = Path(log_dir)
        self.chain_file = chain_file or self.log_dir / ".hmac_chain"
        self.verifier = ChainVerifier(secret_key, self.chain_file)

    def detect_file_tampering(self, log_file: Path) -> tuple[bool, list[str]]:
        """Check a single file for tampering.

        Returns (is_clean, list_of_issues).
        """
        is_valid, errors = self.verifier.verify_file(log_file)
        return is_valid, errors

    def detect_all_tampering(self) -> dict[str, list[str]]:
        """Scan all audit log files for tampering.

        Returns a dict mapping file paths to their issues (empty list = clean).
        """
        issues = {}
        if not self.log_dir.exists():
            return issues

        for jsonl_file in self.log_dir.glob("*.jsonl"):
            if jsonl_file.name.startswith("."):
                continue  # Skip hidden files like .hmac_chain
            is_clean, file_issues = self.detect_file_tampering(jsonl_file)
            if file_issues:
                issues[str(jsonl_file)] = file_issues
            else:
                issues[str(jsonl_file)] = []

        return issues

    def is_chain_broken(self) -> tuple[bool, str]:
        """Check if the overall chain state is broken.

        Returns (is_broken, message).
        """
        return self.verifier.verify_chain_state(self.log_dir)

    def generate_report(self) -> str:
        """Generate a human-readable tampering report."""
        lines = []
        lines.append("=== Audit Chain Tamper Detection Report ===")
        lines.append(f"Log directory: {self.log_dir}")
        lines.append("")

        is_broken, chain_msg = self.is_chain_broken()
        if is_broken:
            lines.append(f"[PASS] {chain_msg}")
        else:
            lines.append(f"[FAIL] {chain_msg}")

        issues = self.detect_all_tampering()
        tampered = [f for f, errs in issues.items() if errs]
        clean = [f for f, errs in issues.items() if not errs]

        lines.append(f"\nFiles checked: {len(issues)}")
        lines.append(f"Clean: {len(clean)}")
        lines.append(f"Tampered: {len(tampered)}")

        if tampered:
            lines.append("\nTampered files:")
            for f in tampered:
                lines.append(f"  - {f}")
                for err in issues[f]:
                    lines.append(f"    {err}")

        return "\n".join(lines)