#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
INSTALL_DIR="$DATA_HOME/zen-cooling"
APPS_DIR="$DATA_HOME/applications"
DESKTOP_FILE="$APPS_DIR/local.zen.Cooling.desktop"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/local.zen.Cooling.desktop"

mkdir -p "$INSTALL_DIR" "$APPS_DIR" "$AUTOSTART_DIR"

if [ "$SRC_DIR" != "$INSTALL_DIR" ]; then
    install -m 644 "$SRC_DIR/app.py" "$INSTALL_DIR/app.py"
    install -m 644 "$SRC_DIR/control.py" "$INSTALL_DIR/control.py"
    install -m 644 "$SRC_DIR/fan.svg" "$INSTALL_DIR/fan.svg"
    install -m 755 "$SRC_DIR/setup-rapl.sh" "$INSTALL_DIR/setup-rapl.sh"
fi

sed "s|@INSTALL_DIR@|$INSTALL_DIR|g" "$SRC_DIR/local.zen.Cooling.desktop.in" > "$DESKTOP_FILE"
chmod 644 "$DESKTOP_FILE"

cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Zen Cooling
Name[ko]=Zen Cooling 팬 제어
Comment=ASUS Zenbook S 16 fan control and power monitor
Exec=/usr/bin/python3 "$INSTALL_DIR/app.py"
Icon=$INSTALL_DIR/fan.svg
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=3
EOF
chmod 644 "$AUTOSTART_FILE"

echo "Installed Zen Cooling to $INSTALL_DIR"
echo "Desktop entry written to $DESKTOP_FILE"
echo "Autostart entry written to $AUTOSTART_FILE"
echo "Optional (live CPU/iGPU/RAM watt breakdown): sudo \"$INSTALL_DIR/setup-rapl.sh\""
