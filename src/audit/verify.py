"""Verify the integrity of an HMAC-signed audit chain."""
import json
import hmac
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

from .fields import AuditFieldModel


class ChainVerifier:
    """Verify HMAC chain integrity across audit log files."""

    def __init__(self, secret_key: bytes, chain_file: Optional[Path] = None):
        self.secret_key = secret_key
        self.chain_file = chain_file or Path("data/audit/.hmac_chain")

    def _load_chain_hashes(self) -> dict[str, str]:
        """Load all stored hashes from chain file.

        Returns a dict mapping file paths to their last recorded hash.
        """
        if not self.chain_file.exists():
            return {}
        result = {}
        with open(self.chain_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(":", 1)
                if len(parts) == 2:
                    file_path, hash_val = parts
                    result[file_path] = hash_val
        return result

    def _entry_to_signable_string(self, entry: AuditFieldModel) -> str:
        """Convert entry to deterministic string for hashing."""
        data = entry.model_dump(mode="json")
        data.pop("signature_hash", None)
        return json.dumps(data, sort_keys=True, ensure_ascii=False)

    def _compute_signature(self, prev_hash: str, entry: AuditFieldModel) -> str:
        """Compute expected HMAC signature for an entry."""
        signable = self._entry_to_signable_string(entry)
        message = f"{prev_hash}{signable}".encode("utf-8")
        return hmac.new(self.secret_key, message, hashlib.sha256).hexdigest()

    def verify_file(self, log_file: Path, start_hash: str = "0" * 64) -> tuple[bool, list[str]]:
        """Verify all entries in a single log file.

        Returns (is_valid, list_of_errors).
        """
        errors = []
        if not log_file.exists():
            errors.append(f"Log file does not exist: {log_file}")
            return False, errors

        prev_hash = start_hash
        with open(log_file, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    entry_dict = json.loads(line)
                    # Reconstruct the AuditFieldModel
                    # Handle case where event_type is already a string value
                    if "event_type" in entry_dict and isinstance(entry_dict["event_type"], str):
                        # Already a string, pass as-is
                        entry = AuditFieldModel(**entry_dict)
                    else:
                        entry = AuditFieldModel(**entry_dict)

                    expected_sig = entry_dict.get("signature_hash")
                    if not expected_sig:
                        errors.append(f"Line {line_num}: Missing signature_hash")
                        continue

                    computed_sig = self._compute_signature(prev_hash, entry)
                    if not hmac.compare_digest(expected_sig, computed_sig):
                        errors.append(
                            f"Line {line_num}: Signature mismatch "
                            f"(expected={computed_sig[:16]}..., got={expected_sig[:16]}...)"
                        )
                    else:
                        prev_hash = expected_sig

                except json.JSONDecodeError as e:
                    errors.append(f"Line {line_num}: Invalid JSON - {e}")
                except Exception as e:
                    errors.append(f"Line {line_num}: Error - {e}")

        return len(errors) == 0, errors

    def verify_chain_state(self, log_dir: Path) -> tuple[bool, str]:
        """Verify chain state across all log files.

        Reads .chain_meta to find the last hash for each file,
        then verifies the chain is continuous.
        """
        chain_hashes = self._load_chain_hashes()
        if not chain_hashes:
            return True, "Chain is empty (genesis state)"

        sorted_files = sorted(chain_hashes.keys())
        errors = []

        for i, file_path in enumerate(sorted_files):
            file_hash = chain_hashes[file_path]
            if i == 0:
                start_hash = "0" * 64
            else:
                start_hash = chain_hashes[sorted_files[i - 1]]

            is_valid, file_errors = self.verify_file(Path(file_path), start_hash)
            if not is_valid:
                errors.extend(file_errors)

        if errors:
            return False, "\n".join(errors)
        return True, f"Chain valid across {len(sorted_files)} file(s)"