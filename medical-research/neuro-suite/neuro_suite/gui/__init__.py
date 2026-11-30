"""PyQt6 Dark-Observatory & FL-41 Desktop Workbench package for neuro_suite."""

from __future__ import annotations

from neuro_suite.gui.app import launch_workbench
from neuro_suite.gui.main_window import NeuroWorkbenchWindow
from neuro_suite.gui.themes import ThemeMode

__all__ = [
    "NeuroWorkbenchWindow",
    "ThemeMode",
    "launch_workbench",
]
