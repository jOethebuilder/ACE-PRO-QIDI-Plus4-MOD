#!/bin/sh
# Install ACE add-on on QIDI Plus4. Run ON the printer, idle only.
# Backs up printer.cfg first. Does not touch QIDI Box files/firmware.
set -e
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
CONFIG_DIR="${CONFIG_DIR:-$HOME/printer_data/config}"
[ -d "$CONFIG_DIR" ] || CONFIG_DIR="$HOME/klipper_config"
STAMP=$(date +%Y%m%d-%H%M%S)
cp "$CONFIG_DIR/printer.cfg" "$CONFIG_DIR/printer.cfg.ace-backup-$STAMP"
echo "Backup: $CONFIG_DIR/printer.cfg.ace-backup-$STAMP"
cp ace.py "$KLIPPER_DIR/klippy/extras/ace.py"
cp ace.cfg "$CONFIG_DIR/ace.cfg"
# Include must go with the other includes at the top, NEVER appended
# at the end: printer.cfg ends with the SAVE_CONFIG block and an
# include after it breaks config parsing (extruder control error,
# the test printer 2026-12-26).
grep -q "include ace.cfg" "$CONFIG_DIR/printer.cfg" || \
  sed -i '0,/^\[include /s//[include ace.cfg]\n[include /' "$CONFIG_DIR/printer.cfg"
# ACE web page into Fluidd web root if present (backup first).
for WEBROOT in "$HOME/fluidd" "$HOME/printer_data/www" "/home/mks/fluidd"; do
  if [ -d "$WEBROOT" ] && [ -f ace.html ]; then
    [ -f "$WEBROOT/ace.html" ] && cp "$WEBROOT/ace.html" "$WEBROOT/ace.html.ace-backup-$STAMP"
    cp ace.html "$WEBROOT/ace.html"
    echo "ACE page: $WEBROOT/ace.html (open http://<printer-ip>/ace.html)"
    break
  fi
done
# pyserial must be importable by klippy-env (QIDI stock is Python 3.7)
"$HOME/klippy-env/bin/python" -c "import serial" 2>/dev/null || \
  echo "WARNING: pyserial missing in klippy-env. Install: ~/klippy-env/bin/pip install pyserial"
echo "Installed. Restart Klipper when printer is idle: sudo systemctl restart klipper"
echo "Then: ACE_ON, ACE_STATUS. Box mode/auto-reload must be OFF first."
