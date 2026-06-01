"""Configuration loader: YAML loading + environment variable override."""

import os
from pathlib import Path
from typing import Any

import yaml


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML config file, with environment variable overrides.

    Environment variables take precedence over YAML values using the
    prefix CFG_ + hierarchical key joined by __ (e.g. CFG_escalation__l1__role).
    """
    if config_path is None:
        config_path = os.environ.get("CFG_CONFIG_PATH", "config.yaml")

    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if config is None:
        config = {}

    _apply_env_overrides(config)
    return config


def _apply_env_overrides(config: dict[str, Any], prefix: str = "CFG", parent_key: str = "") -> None:
    """Recursively apply environment variable overrides to config dict."""
    for key, value in config.items():
        full_key = f"{parent_key}__{key}" if parent_key else key
        env_key = f"{prefix}_{full_key.upper().replace('-', '_')}"
        env_val = os.environ.get(env_key)
        if env_val is not None:
            # Try to preserve type where possible
            if isinstance(value, bool):
                config[key] = env_val.lower() in ("true", "1", "yes")
            elif isinstance(value, int):
                try:
                    config[key] = int(env_val)
                except ValueError:
                    pass
            elif isinstance(value, float):
                try:
                    config[key] = float(env_val)
                except ValueError:
                    pass
            else:
                config[key] = env_val
        elif isinstance(value, dict):
            _apply_env_overrides(value, prefix, full_key)
