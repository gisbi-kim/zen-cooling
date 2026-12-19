#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
INSTALL_DIR="$DATA_HOME/zen-cooling"
APPS_DIR="$DATA_HOME/applications"
DESKTOP_FILE="$APPS_DIR/local.zen.Cooling.desktop"

mkdir -p "$INSTALL_DIR" "$APPS_DIR"

if [ "$SRC_DIR" != "$INSTALL_DIR" ]; then
    install -m 644 "$SRC_DIR/app.py" "$INSTALL_DIR/app.py"
    install -m 644 "$SRC_DIR/control.py" "$INSTALL_DIR/control.py"
    install -m 644 "$SRC_DIR/fan.svg" "$INSTALL_DIR/fan.svg"
    install -m 755 "$SRC_DIR/setup-rapl.sh" "$INSTALL_DIR/setup-rapl.sh"
fi

sed "s|@INSTALL_DIR@|$INSTALL_DIR|g" "$SRC_DIR/local.zen.Cooling.desktop.in" > "$DESKTOP_FILE"
chmod 644 "$DESKTOP_FILE"

echo "Installed Zen Cooling to $INSTALL_DIR"
echo "Desktop entry written to $DESKTOP_FILE"
echo "Optional (live CPU/iGPU/RAM watt breakdown): sudo \"$INSTALL_DIR/setup-rapl.sh\""
