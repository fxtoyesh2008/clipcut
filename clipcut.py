#!/usr/bin/env python3
"""Run ClipCut without installing: python clipcut.py video.mp4 --start 1:30 --end 2:05"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from clipcut.cli import main
if __name__ == "__main__":
    raise SystemExit(main())
  
