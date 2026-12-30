#!/bin/sh
# ACE PRO- QIDI Plus4 MOD installer. Run ON the printer over SSH, idle only.
set -eu
cd "$(dirname "$0")"
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"
[ -d "$CONFIG_DIR" ] || CONFIG_DIR="$HOME/klipper_config"
[ -f "$CONFIG_DIR/printer.cfg" ] || { echo "ERROR: printer.cfg not found in $CONFIG_DIR"; exit 1; }
[ -d "$KLIPPER_DIR/klippy/extras" ] || { echo "ERROR: Klipper extras folder not found: $KLIPPER_DIR/klippy/extras"; exit 1; }
for f in ace.py ace.cfg ace.html; do [ -f "$f" ] || { echo "ERROR: missing $f - unzip the whole release first"; exit 1; }; done
if [ "${1:-}" != "--yes" ]; then
  echo "Printer must be IDLE. QIDI Boxes unhooked, Box mode and auto-reload OFF."
  printf "Type INSTALL to continue: "; read ans; [ "$ans" = "INSTALL" ] || { echo "Stopped. Nothing changed."; exit 1; }
fi
STAMP=$(date +%Y%m%d-%H%M%S)
BACKUP="$CONFIG_DIR/ace-backup-$STAMP"; mkdir -p "$BACKUP"
for f in printer.cfg saved_variables.cfg box.cfg spoolman_qidi_box1.cfg spoolman_qidi_box2.cfg; do
  [ -f "$CONFIG_DIR/$f" ] && cp "$CONFIG_DIR/$f" "$BACKUP/$f"
done
echo "Backup folder: $BACKUP"
cp ace.py "$KLIPPER_DIR/klippy/extras/ace.py"
cp ace.cfg "$CONFIG_DIR/ace.cfg"
# Disable Spoolman Box includes (their T0-T7 clash with ACE T0-T3). Marker lets remove.sh undo exactly this.
sed -i 's|^\[include spoolman_qidi_box\([12]\)\.cfg\]|# ACE-MOD-DISABLED [include spoolman_qidi_box\1.cfg]|' "$CONFIG_DIR/printer.cfg"
# Include with other includes at TOP, never after SAVE_CONFIG at end.
if ! grep -q '^\[include ace.cfg\]' "$CONFIG_DIR/printer.cfg"; then
  if grep -q '^\[include ' "$CONFIG_DIR/printer.cfg"; then
    sed -i '0,/^\[include /s//[include ace.cfg]\n[include /' "$CONFIG_DIR/printer.cfg"
  else
    sed -i '1i [include ace.cfg]' "$CONFIG_DIR/printer.cfg"
  fi
fi
for WEBROOT in "$HOME/fluidd" "$HOME/printer_data/www" "/home/mks/fluidd"; do
  if [ -d "$WEBROOT" ]; then
    [ -f "$WEBROOT/ace.html" ] && cp "$WEBROOT/ace.html" "$BACKUP/ace.html"
    cp ace.html "$WEBROOT/ace.html"; echo "ACE page installed: http://<printer-ip>/ace.html"; break
  fi
done
if [ -x "$HOME/klippy-env/bin/python" ]; then
  "$HOME/klippy-env/bin/python" -c "import serial" 2>/dev/null || "$HOME/klippy-env/bin/pip" install pyserial || echo "WARNING: install pyserial: ~/klippy-env/bin/pip install pyserial"
fi
echo "Restarting Klipper (full service restart, loads ace.py)..."
if systemctl restart klipper 2>/dev/null || sudo systemctl restart klipper; then echo "Klipper restarted."; else echo "WARNING: restart manually: sudo systemctl restart klipper"; fi
sleep 5
# Best effort ACE_ON via Moonraker on the printer itself.
curl -s -m 5 -X POST "http://127.0.0.1:7125/printer/gcode/script" -H 'Content-Type: application/json' -d '{"script":"ACE_ON\nACE_STATUS"}' >/dev/null 2>&1 && echo "Sent ACE_ON + ACE_STATUS." || echo "Now send ACE_ON then ACE_STATUS in Fluidd console."
echo "Done. Open http://<printer-ip>/ace.html  Backup: $BACKUP"
