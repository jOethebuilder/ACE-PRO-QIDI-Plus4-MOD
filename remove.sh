#!/bin/sh
# Remove ACE add-on. Run ON the printer, idle only. Restores nothing
# else; your printer.cfg.ace-backup-* files stay for manual rollback.
set -e
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"
[ -d "$CONFIG_DIR" ] || CONFIG_DIR="$HOME/klipper_config"
STAMP=$(date +%Y%m%d-%H%M%S)
cp "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR/printer.cfg.ace-remove-backup-$STAMP"
sed -i '/include ace.cfg/d' "$CONFIG_DIR/printer.cfg"
rm -f "$KLIPPER_DIR/klippy/extras/ace.py" "$CONFIG_DIR/ace.cfg"
find "$KLIPPER_DIR/klippy/extras" -name "ace*.pyc" -delete 2>/dev/null || true
echo "Removed. Restart Klipper when idle: sudo systemctl restart klipper"
echo "Rollback backup: $CONFIG_DIR/printer.cfg.ace-remove-backup-$STAMP"
