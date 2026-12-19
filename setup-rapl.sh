#!/usr/bin/env bash
set -euo pipefail

CONF="/etc/tmpfiles.d/zen-cooling-rapl.conf"
cat > "$CONF" <<'EOF'
z /sys/class/powercap/intel-rapl:*/energy_uj 0444 root root -
z /sys/class/powercap/intel-rapl:*:*/energy_uj 0444 root root -
EOF

if command -v systemd-tmpfiles >/dev/null 2>&1; then
    systemd-tmpfiles --prefix=/sys/class/powercap --create "$CONF" || true
fi

for f in /sys/class/powercap/intel-rapl:*/energy_uj /sys/class/powercap/intel-rapl:*:*/energy_uj; do
    [ -e "$f" ] && chmod 0444 "$f"
done

echo "RAPL energy_uj permissions configured ($CONF)"
