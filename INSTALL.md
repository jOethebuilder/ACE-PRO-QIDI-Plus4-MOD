# Easy install — one zip, SSH, one command

## Download
Download **ACE-PRO-QIDI-Plus4-MOD.zip** from this repo's Releases (or the zip in this repo), then copy it to the printer and SSH in.

```sh
scp ACE-PRO-QIDI-Plus4-MOD.zip mks@<printer-ip>:~/
ssh mks@<printer-ip>
unzip -o ACE-PRO-QIDI-Plus4-MOD.zip
cd ACE-PRO-QIDI-Plus4-MOD
chmod +x install.sh remove.sh
./install.sh
```

Replace `<printer-ip>` with your printer IP. Username is `mks` on a stock Plus 4.

## Before you run it
1. Printer idle, never mid-print.
2. QIDI Boxes unhooked. Box mode and auto-reload OFF in printer settings.
3. ACE Pro (gen 1, plain USB) powered and plugged into printer USB / QIDI USB adapter. Tubes connected. Cable hookup: [ADAPTER.md](ADAPTER.md) and [ACE_Pro_Test_Cable_Guide.pdf](ACE_Pro_Test_Cable_Guide.pdf) — kept in the zip.

## What install.sh does for you
- Backs up `printer.cfg`, `saved_variables.cfg`, `box.cfg`, Spoolman Box configs to `~/printer_data/config/ace-backup-<date-time>/`
- Copies `ace.py` to Klipper extras, `ace.cfg` to config, `ace.html` to Fluidd web root (stock Fluidd untouched)
- Disables Spoolman Box includes so T0-T7 do not clash with ACE T0-T3
- Adds `[include ace.cfg]` at the **top** with the other includes, never at the end after SAVE_CONFIG
- Checks/installs `pyserial` in klippy-env
- Full Klipper service restart (`systemctl restart klipper`), then tries `ACE_ON` + `ACE_STATUS`

Then open `http://<printer-ip>/ace.html`. After every restart send `ACE_ON` again. First Load on each lane calibrates automatically.

## Remove / rollback
```sh
cd ~/ACE-PRO-QIDI-Plus4-MOD
./remove.sh
```
That backs up, removes ACE files/include/page, restores Spoolman Box includes, restarts Klipper. Reconnect Boxes and turn Box mode/auto-reload back ON. Full rollback is restoring `printer.cfg` from the `ace-backup-*` folder.
