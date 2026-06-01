"""Unit tests for config/version.py."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure config module is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.version import (
    save_version,
    load_version,
    list_versions,
    switch_version,
    rollback,
)


@pytest.fixture
def clean_db():
    """Use a temp db for each test."""
    import config.version

    old_db = config.version._DB_PATH
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        config.version._DB_PATH = Path(f.name)
    yield
    config.version._DB_PATH = old_db


@pytest.fixture
def sample_config():
    return {
        "departments": {
            "内科": {
                "阿司匹林": {
                    "高风险": {"timeout_minutes": 5, "escalation": ["L1"]}
                }
            }
        }
    }


def test_save_and_load(clean_db, sample_config):
    ver, patch = save_version(sample_config, version="1.0", patch=1)
    assert ver == "1.0"
    assert patch == 1

    loaded = load_version("1.0", 1)
    assert loaded == sample_config


def test_list_versions(clean_db, sample_config):
    save_version(sample_config, version="1.0", patch=1)
    save_version(sample_config, version="1.0", patch=2)
    save_version(sample_config, version="1.0", patch=3)

    versions = list_versions()
    assert len(versions) == 3
    # Should be newest first
    assert versions[0]["patch"] == 3
    assert versions[1]["patch"] == 2
    assert versions[2]["patch"] == 1


def test_switch_version(clean_db, sample_config):
    save_version(sample_config, version="1.0", patch=1)
    config2 = {"departments": {"外科": {"布洛芬": {"高风险": {"timeout_minutes": 10}}}}}
    save_version(config2, version="1.0", patch=2)

    switched = switch_version("1.0", 1, actor="test_user")
    assert switched == sample_config


def test_rollback(clean_db, sample_config):
    save_version(sample_config, version="1.0", patch=1)
    config2 = {"departments": {"外科": {"布洛芬": {"高风险": {"timeout_minutes": 10}}}}}
    save_version(config2, version="1.0", patch=2)

    rolled = rollback(actor="test_user")
    assert rolled == sample_config

    # Now only 1 version remains
    versions = list_versions()
    assert len(versions) == 1
    assert versions[0]["patch"] == 1


def test_load_nonexistent(clean_db):
    result = load_version("99.0", 99)
    assert result is None


def test_rollback_single_version(clean_db, sample_config):
    """Rollback with only one version should return None."""
    save_version(sample_config, version="1.0", patch=1)
    result = rollback()
    assert result is None


def test_auto_increment_version(clean_db, sample_config):
    """When version/patch not provided, auto-increment."""
    v1, p1 = save_version(sample_config)
    v2, p2 = save_version(sample_config)
    assert v1 == v2
    assert p2 == p1 + 1