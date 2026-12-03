#!/usr/bin/env python3
"""Shortcut: `python corpus/run.py` is `python tests/run_corpus.py` (the runner lives in tests/, see team/INTERFACE.md)."""
import os
import runpy
import sys

sys.argv[0] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "run_corpus.py")
runpy.run_path(sys.argv[0], run_name="__main__")
