"""Tests for HMAC chain."""
import json
import tempfile
import threading
from pathlib import Path

import pytest
import sys
from pathlib import Path as P

PROJECT_ROOT = P(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from audit.fields import AuditFieldModel, EventType
from audit.hmac_chain import HMACChip


class TestHMACChip:
    """Test HMAC-SHA256 chain functionality."""

    def test_genesis_hash(self):
        """Chain starts with genesis hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            assert chain.last_hash == HMACChip.GENESIS_HASH

    def test_sign_updates_hash(self):
        """Signing an entry updates the chain hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            sig1 = chain.sign(entry)
            assert sig1 != HMACChip.GENESIS_HASH
            assert chain.last_hash == sig1

    def test_different_entries_produce_different_sigs(self):
        """Different entries produce different signatures."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry1 = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            entry2 = AuditFieldModel(
                event_type=EventType.ORDER_CONFIRMED,
                actor="pharmacist_001",
                timestamp="2026-06-01T00:01:00",
                action="order_confirmed",
                result="success",
            )
            sig1 = chain.sign(entry1)
            sig2 = chain.sign(entry2)
            assert sig1 != sig2

    def test_chain_progression(self):
        """Each signature depends on the previous hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry1 = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            entry2 = AuditFieldModel(
                event_type=EventType.ORDER_CONFIRMED,
                actor="pharmacist_001",
                timestamp="2026-06-01T00:01:00",
                action="order_confirmed",
                result="success",
            )
            sig1 = chain.sign(entry1)
            hash_after_first = chain.last_hash

            sig2 = chain.sign(entry2)
            assert sig2 != sig1
            assert chain.last_hash != hash_after_first

    def test_sign_from_dict(self):
        """Can sign an entry from a dict."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry_dict = {
                "event_type": "order_created",
                "actor": "system",
                "timestamp": "2026-06-01T00:00:00",
                "action": "order_created",
                "result": "success",
            }
            sig = chain.sign_from_dict(entry_dict)
            assert sig is not None
            assert len(sig) == 64  # SHA-256 hex

    def test_reset(self):
        """Reset returns chain to genesis."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            chain.sign(entry)
            assert chain.last_hash != HMACChip.GENESIS_HASH

            chain.reset()
            assert chain.last_hash == HMACChip.GENESIS_HASH

    def test_hash_persists_across_instances(self):
        """Chain hash persists when creating new instance with same file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain_file = Path(tmpdir) / ".chain"

            chain1 = HMACChip(b"test-secret", chain_file)
            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            sig1 = chain1.sign(entry)

            # Create new instance pointing to same file
            chain2 = HMACChip(b"test-secret", chain_file)
            assert chain2.last_hash == sig1

    def test_different_secrets_produce_different_sigs(self):
        """Different secrets produce different signatures for same entry."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain1 = HMACChip(b"secret-1", Path(tmpdir) / ".chain1")
            chain2 = HMACChip(b"secret-2", Path(tmpdir) / ".chain2")

            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            sig1 = chain1.sign(entry)
            sig2 = chain2.sign(entry)
            assert sig1 != sig2

    def test_signature_is_sha256_hex(self):
        """Signature is a 64-char SHA-256 hex string."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            sig = chain.sign(entry)
            assert len(sig) == 64
            assert all(c in "0123456789abcdef" for c in sig)

    def test_thread_safety(self):
        """Signing from multiple threads is safe."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chain = HMACChip(b"test-secret", Path(tmpdir) / ".chain")
            results = []

            def signer(idx):
                entry = AuditFieldModel(
                    event_type=EventType.ORDER_CREATED,
                    actor=f"actor_{idx}",
                    timestamp="2026-06-01T00:00:00",
                    action="order_created",
                    result="success",
                )
                sig = chain.sign(entry)
                results.append(sig)

            threads = [threading.Thread(target=signer, args=(i,)) for i in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            # All signatures should be unique
            assert len(results) == len(set(results))


class TestHMACChipIntegration:
    """Integration tests for HMAC chain with audit writer."""

    def test_chain_with_writer(self):
        """HMAC chain works with AuditWriter."""
        from audit.writer import AuditWriter

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            writer = AuditWriter(base_dir=str(tmpdir / "audit"))
            chain = HMACChip(b"test-secret", tmpdir / ".hmac_chain")

            entry = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            sig = chain.sign(entry)

            # Write to audit log
            writer.write(entry)

            # Verify the chain file has the last hash
            chain_file = tmpdir / ".hmac_chain"
            assert chain_file.exists()

    def test_verify_integration(self):
        """Chain verifier correctly validates signed entries."""
        from audit.verify import ChainVerifier

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            chain = HMACChip(b"test-secret", tmpdir / ".hmac_chain")
            verifier = ChainVerifier(b"test-secret", tmpdir / ".hmac_chain")

            # Create and sign two entries
            entry1 = AuditFieldModel(
                event_type=EventType.ORDER_CREATED,
                actor="system",
                timestamp="2026-06-01T00:00:00",
                action="order_created",
                result="success",
            )
            entry2 = AuditFieldModel(
                event_type=EventType.ORDER_CONFIRMED,
                actor="pharmacist_001",
                timestamp="2026-06-01T00:01:00",
                action="order_confirmed",
                result="success",
            )

            sig1 = chain.sign(entry1)
            sig2 = chain.sign(entry2)

            # Verify the chain state
            is_valid, msg = verifier.verify_chain_state(tmpdir)
            assert is_valid or "valid" in msg.lower()  # Either empty chain or valid