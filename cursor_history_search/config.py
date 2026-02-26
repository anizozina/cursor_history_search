"""Paths and terminal color constants."""

from pathlib import Path

WORKSPACE_STORAGE = Path.home() / "Library/Application Support/Cursor/User/workspaceStorage"
GLOBAL_STORAGE = Path.home() / "Library/Application Support/Cursor/User/globalStorage/state.vscdb"
PROJECTS_DIR = Path.home() / ".cursor/projects"

ROLE_COLORS: dict[str, str] = {
    "user": "\033[36m",
    "assistant": "\033[33m",
    "system": "\033[2m",
}

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
HIGHLIGHT_BG = "\033[43m\033[30m"


def disable_colors() -> None:
    """Replace all color codes with empty strings (for --no-color)."""
    global RESET, BOLD, DIM, GREEN, RED, MAGENTA, CYAN, HIGHLIGHT_BG
    RESET = BOLD = DIM = GREEN = RED = MAGENTA = CYAN = HIGHLIGHT_BG = ""
    ROLE_COLORS.clear()
