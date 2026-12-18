"""Configure import path so pure domain modules under logic/ can be tested without Home Assistant."""
from __future__ import annotations

import sys
from pathlib import Path

COMPONENT_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "ev_cockpit"
if str(COMPONENT_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENT_DIR))
