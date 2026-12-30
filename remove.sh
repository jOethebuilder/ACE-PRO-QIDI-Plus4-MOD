#!/bin/sh
# Remove ACE mod, restore Spoolman Box includes. Run ON printer, idle only.
set -eu
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"
[ -d "$CONFIG_DIR" ] || CONFIG_DIR="$HOME/klipper_config"
STAMP=$(date +%Y%m%d-%H%M%S); BACKUP="$CONFIG_DIR/ace-remove-backup-$STAMP"; mkdir -p "$BACKUP"
cp "$CONFIG_DIR/printer.cfg" "$BACKUP/printer.cfg"
sed -i '/^\[include ace.cfg\]/d' "$CONFIG_DIR/printer.cfg"
sed -i 's|^# ACE-MOD-DISABLED \[include spoolman_qidi_box\([12]\)\.cfg\]|[include spoolman_qidi_box\1.cfg]|' "$CONFIG_DIR/printer.cfg"
rm -f "$KLIPPER_DIR/klippy/extras/ace.py" "$CONFIG_DIR/ace.cfg"
find "$KLIPPER_DIR/klippy/extras" -name 'ace*.pyc' -delete 2>/dev/null || true
for WEBROOT in "$HOME/fluidd" "$HOME/printer_data/www" "/home/mks/fluidd"; do [ -f "$WEBROOT/ace.html" ] && rm -f "$WEBROOT/ace.html"; done
echo "Restarting Klipper..."
systemctl restart klipper 2>/dev/null || sudo systemctl restart klipper || echo "Restart manually: sudo systemctl restart klipper"
echo "Removed. Reconnect QIDI Boxes, turn Box mode/auto-reload back ON. Backup: $BACKUP"
echo "Full rollback: restore printer.cfg from your ace-backup-* folder in $CONFIG_DIR"
