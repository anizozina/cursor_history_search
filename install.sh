#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing cursor-history-search..."

pip3 install --quiet -e "$SCRIPT_DIR"

pip3 install --quiet pytest

SHELL_RC=""
if [[ -f "$HOME/.zshrc" ]]; then
    SHELL_RC="$HOME/.zshrc"
elif [[ -f "$HOME/.bashrc" ]]; then
    SHELL_RC="$HOME/.bashrc"
fi

if [[ -n "$SHELL_RC" ]]; then
    OLD_ALIAS='alias cursor-search="python3 ~/.cursor/tools/search-cursor-history.py"'
    NEW_ALIAS='alias cursor-search="python3 -m cursor_history_search"'

    if grep -qF "$OLD_ALIAS" "$SHELL_RC" 2>/dev/null; then
        sed -i '' "s|$OLD_ALIAS|$NEW_ALIAS|" "$SHELL_RC"
        echo "Updated alias in $SHELL_RC"
    elif ! grep -qF "$NEW_ALIAS" "$SHELL_RC" 2>/dev/null; then
        {
            echo ""
            echo "# Cursor chat history search"
            echo "$NEW_ALIAS"
        } >> "$SHELL_RC"
        echo "Added alias to $SHELL_RC"
    else
        echo "Alias already configured in $SHELL_RC"
    fi
fi

echo ""
echo "Done! Usage:"
echo "  cursor-search \"keyword\"              # via pip-installed entry point"
echo "  python3 -m cursor_history_search \"keyword\"  # via module"
echo ""
echo "Run tests:"
echo "  cd $SCRIPT_DIR && pytest"
