#!/usr/bin/env python3
"""Evolve CLI entry point.

Usage:
    python evolve.py <command> [options]
"""
import sys
from pathlib import Path

# Add the scripts directory to the path so evolve_runtime is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evolve_runtime.cli import main

if __name__ == "__main__":
    main()
