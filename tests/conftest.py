"""Pytest configuration to fix sys.path for this project."""
import sys
from pathlib import Path

# This file is in cis-order-backpressure-engine/tests/
# Project root is two levels up
project_root = Path(__file__).parent.parent
src_path = project_root / "src"

# Remove any paths that contain XUNHUAN or other problematic directories
clean_paths = []
for p in sys.path:
    if 'XUNHUAN' not in p and 'XianZhou' not in p and p != '':
        clean_paths.append(p)

# Insert our paths at the beginning
sys.path = [str(project_root), str(src_path)] + clean_paths