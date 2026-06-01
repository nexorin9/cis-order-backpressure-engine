"""HMAC-SHA256 chain for audit log tamper detection.

Each log entry contains the hash of the previous entry, forming an
immutable chain that can be verified for integrity.
"""
import hashlib
import hmac
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .fields import AuditFieldModel


class HMACChip:
    """HMAC-SHA256 chain writer for audit logs.

    Each entry's signature_hash = HMAC-SHA256(previous_hash + current_entry_data)
    The chain starts with a genesis hash when no previous entry exists.
    """

    GENESIS_HASH = "0" * 64  # 64 hex chars (SHA-256)

    def __init__(self, secret_key: bytes, chain_file: Optional[Path] = None):
        self.secret_key = secret_key
        self.chain_file = chain_file or Path("data/audit/.hmac_chain")
        self._ensure_chain_dir()
        self._current_hash = self._load_last_hash()

    def _ensure_chain_dir(self) -> None:
        self.chain_file.parent.mkdir(parents=True, exist_ok=True)

    def _load_last_hash(self) -> str:
        """Load the last hash from chain file, or genesis if none exists."""
        if not self.chain_file.exists():
            return self.GENESIS_HASH
        with open(self.chain_file, "r", encoding="utf-8") as f:
            return f.read().strip()

    def _save_hash(self, hash_value: str) -> None:
        """Persist the last hash to chain file."""
        with open(self.chain_file, "w", encoding="utf-8") as f:
            f.write(hash_value)

    def _compute_entry_signature(self, prev_hash: str, entry_data: str) -> str:
        """Compute HMAC-SHA256 signature for an entry."""
        message = f"{prev_hash}{entry_data}".encode("utf-8")
        return hmac.new(self.secret_key, message, hashlib.sha256).hexdigest()

    def _entry_to_signable_string(self, entry: AuditFieldModel) -> str:
        """Convert entry to deterministic string for hashing."""
        data = entry.model_dump(mode="json")
        # Remove signature_hash from signable data to avoid circular dependency
        data.pop("signature_hash", None)
        # Sort keys for deterministic output
        return json.dumps(data, sort_keys=True, ensure_ascii=False)

    def sign(self, entry: AuditFieldModel) -> str:
        """Sign an audit entry and return its signature hash.

        Updates internal state with the new hash.
        """
        signable = self._entry_to_signable_string(entry)
        signature = self._compute_entry_signature(self._current_hash, signable)

        # Update chain state
        self._current_hash = signature
        self._save_hash(signature)

        return signature

    def sign_from_dict(self, entry_dict: dict) -> str:
        """Sign an entry from a dict (creates AuditFieldModel internally)."""
        # Remove any existing signature_hash to avoid interference
        entry_dict_copy = entry_dict.copy()
        entry_dict_copy.pop("signature_hash", None)
        entry = AuditFieldModel(**entry_dict_copy)
        return self.sign(entry)

    @property
    def last_hash(self) -> str:
        """Return the current last hash in the chain."""
        return self._current_hash

    def reset(self) -> None:
        """Reset the chain to genesis (for testing only)."""
        self._current_hash = self.GENESIS_HASH
        if self.chain_file.exists():
            self.chain_file.unlink()
        self._save_hash(self._current_hash)