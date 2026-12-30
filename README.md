# ACE PRO- QIDI Plus4 MOD

Use an Anycubic ACE Pro (first generation, plain USB) as the
multi-color filament system on a QIDI Plus 4, instead of the QIDI
Boxes.

This is a Klipper add-on that runs inside the printer. It is not a
firmware modification and it does not replace stock Fluidd. Removing
it is deleting its files and restarting Klipper (see
[Remove / rollback](#remove--rollback)).

**Status:** a two-color print (load, mid-print cut/swap, purge,
print, end unload) has completed successfully on a Plus 4 with the
ACE Pro connected through the QIDI USB adapter. This is still a
hobby add-on: install it supervised, keep your backups, and watch
the first loads and the first print.

## Download — Release 1.0.1 (one zip)

**[Download ACE-PRO-QIDI-Plus4-MOD.zip (Release 1.0.1)](https://github.com/jOethebuilder/ACE-PRO-QIDI-Plus4-MOD/releases/download/v1.0.1/ACE-PRO-QIDI-Plus4-MOD.zip)**

One zip. Copy it to the printer, SSH in, unzip, run `./install.sh`:

```sh
scp ACE-PRO-QIDI-Plus4-MOD.zip mks@<printer-ip>:~/
ssh mks@<printer-ip>
unzip -o ACE-PRO-QIDI-Plus4-MOD.zip
cd ACE-PRO-QIDI-Plus4-MOD
chmod +x install.sh remove.sh
./install.sh
```

Full plain steps, what the installer does, and remove/rollback: [INSTALL.md](INSTALL.md). Cable hookup PDF and adapter docs are kept unchanged: [ACE_Pro_Test_Cable_Guide.pdf](ACE_Pro_Test_Cable_Guide.pdf), [ADAPTER.md](ADAPTER.md).

## What you need

- QIDI Plus 4 with stock firmware / stock Fluidd.
- Anycubic ACE Pro (first generation, plain USB serial). The ACE 2
  Pro is a different unit (RS-485) and is **not** covered by this
  add-on.
- A USB connection from the ACE Pro to the printer. Connecting
  through the QIDI USB adapter works; a free printer USB port also
  works. See [ADAPTER.md](ADAPTER.md) and the
  [ACE Pro Test Cable Guide (PDF)](ACE_Pro_Test_Cable_Guide.pdf)
  for how to hook it up.
- Filament tubes from the ACE outlets to the printer's filament
  adapter/hub, and from there to the toolhead.
- SSH access to the printer, and the printer idle (never install,
  remove, or restart Klipper mid-print).

## How it works

- The QIDI Boxes are unhooked / Box mode is off. This add-on takes
  over the slicer's tool commands: `T0` = ACE slot 1, `T1` = slot 2,
  `T2` = slot 3, `T3` = slot 4.
- Loads feed until the toolhead hall filament-width sensor trips,
  then feed a little more so the tip reaches the extruder gears.
  The first load on each lane calibrates that lane automatically —
  there is no length to type in.
- On a swap, the old lane is cut with direct cutter moves, pulled
  back past the adapter merge (not all the way to the ACE), the new
  lane loads, and a 125 mm purge runs before the slicer's own
  flush. The nozzle stays hot through the whole swap.
- Feed assist (`start_feed_assist`) is armed on the loaded lane
  before purging and stays on while printing, for every lane.
  Without it the extruder alone has to pull filament through the
  ACE, adapter, and tube, and a lane can starve.
- The first lane loads before `PRINT_START` enables the runout
  sensors, so print start does not pause on an empty filament path.
- RFID spools show their detected type/color on the ACE page.
  Manual type/color setting for non-RFID spools is not proven to
  stick on the ACE yet (see [Known limits](#known-limits)).

## Browser page

After installing, open the ACE page in your browser:

```
http://<printer-ip>/ace.html
```

Replace `<printer-ip>` with your printer's IP address (the same
address you use for Fluidd). The page shows the ACE slots on top
with your real, untouched Fluidd underneath. It has Load, Unload,
Eject, dryer, and Recalibrate controls per lane, and shows each
lane's detected type/color, calibrated length, and position.

## Install

Printer idle, ACE powered and plugged in by USB, tubes connected.

1. **Turn the QIDI Boxes off first.** Unhook the Boxes, or turn Box
   mode and auto-reload OFF in the printer settings. The Box and
   the ACE must never drive filament at the same time. This add-on
   defines `T0`–`T3`, which clash with the Box tool macros if both
   are loaded.
2. **Back up.** Copy these somewhere safe before changing anything:
   - `~/printer_data/config/printer.cfg`
   - any `spoolman_qidi_box*.cfg` files
   - `~/printer_data/config/saved_variables.cfg`
   - `box.cfg` if present
   The install script also makes a timestamped `printer.cfg` backup.
3. **Disable the Spoolman Box includes.** In `printer.cfg`, comment
   out the include lines for the Spoolman Box configs (for example
   `[include spoolman_qidi_box1.cfg]`), so their `T0`–`T7` macros do
   not duplicate this add-on's `T0`–`T3`.
4. **Copy the files onto the printer** (for example with `scp`, or
   download this repo on the printer), then run the installer from
   the folder containing the files:

   ```sh
   chmod +x install.sh remove.sh
   ./install.sh
   ```

   The installer:
   - backs up `printer.cfg` with a timestamp,
   - copies `ace.py` to `~/klipper/klippy/extras/ace.py`,
   - copies `ace.cfg` to `~/printer_data/config/ace.cfg`,
   - adds `[include ace.cfg]` with the other includes near the top
     of `printer.cfg` — never at the end, because `printer.cfg`
     ends with the SAVE_CONFIG block and an include after it breaks
     config parsing,
   - copies `ace.html` into the Fluidd web root if it finds one
     (backing up any existing `ace.html` first),
   - warns if `pyserial` is missing from `klippy-env`.
5. **Install pyserial if warned:**

   ```sh
   ~/klippy-env/bin/pip install pyserial
   ```
6. **Restart Klipper as a service** (a full service restart, not
   just the `RESTART` G-code, so the new Python module loads):

   ```sh
   sudo systemctl restart klipper
   ```
7. **Turn ACE mode on.** ACE mode resets to OFF after every Klipper
   or printer restart, so send this after each restart, from the
   Fluidd console or the ACE page:

   ```
   ACE_ON
   ACE_STATUS
   ```

   `ACE_STATUS` should show the ACE connected and ready. If the ACE
   was powered on after the printer, it connects automatically —
   power order does not matter.
8. **Open the ACE page** at `http://<printer-ip>/ace.html` and
   check your slots show up.

### Manual install (without the script)

If you prefer to place files yourself:

1. Copy `ace.py` to `~/klipper/klippy/extras/ace.py`.
2. Copy `ace.cfg` to `~/printer_data/config/ace.cfg`.
3. Add `[include ace.cfg]` with the other includes near the top of
   `printer.cfg` (never after the SAVE_CONFIG block).
4. Copy `ace.html` to the Fluidd web root (on the Plus 4 this is
   typically `~/fluidd/ace.html`); back up any existing file first.
5. Make sure `pyserial` is importable by `klippy-env`.
6. `sudo systemctl restart klipper`, then `ACE_ON`, `ACE_STATUS`.

## First use: calibration

Calibration is automatic. Load a spool in a lane, feed its filament
into the ACE outlet as usual, then press **Load** on the ACE page
(or send `ACE_LOAD SLOT=1`). The first load on that lane feeds
until the toolhead hall sensor trips, remembers the length, feeds
the tip to the extruder gears, and purges. Repeat once per lane as
you install spools.

If you move the ACE or change tube lengths, recalibrate: press
**Recalibrate lane** on the ACE page (or `ACE_RECALIBRATE SLOT=1`;
`SLOT=0` clears all lanes), then Load again. Recalibrate is refused
while a lane is loaded/parked or the hall sensor sees filament —
unload/eject first.

Watch the first load on each lane. If a load feeds a long way and
never trips the hall sensor, stop and check the tube path and that
the filament tail is actually in the ACE outlet.

## Slicer setup

- Set slicer filaments 1–4 in the same order as ACE slots 1–4
  (`T0`=slot 1 … `T3`=slot 4). The slicer cannot read ACE colors by
  itself, and the stock printer screen will not show ACE colors —
  the ACE page does.
- With the Boxes unhooked, the slicer may show the Box slots as
  unmapped/external and offer to synchronize them. **Cancel that
  dialog; do not synchronize.** The G-code still carries `T0`–`T3`,
  and this add-on handles the swaps.
- A normal multi-color slice works as-is: the add-on maps the
  slicer's tool-change commands (`CUT_FILAMENT`, `UNLOAD_Tn`,
  `T[next]`, flush, end unload) to ACE moves, with its own purge
  before the slicer flush so the old color clears.

## Commands

Send these from the Fluidd console or use the ACE page buttons.

| Command | What it does |
| --- | --- |
| `ACE_ON` / `ACE_OFF` | Turn ACE mode on/off. Needed after every restart. Commands refuse to run while OFF. |
| `ACE_STATUS` | Show ACE connection, slots, loaded lane, dryer state. |
| `ACE_LOAD SLOT=1` | Load a lane (first load calibrates). Optional `TEMP=220`. |
| `ACE_UNLOAD SLOT=1` | Cut, purge, and park the lane past the adapter merge. |
| `ACE_CHANGE SLOT=2` | Full standalone swap to a lane. |
| `ACE_EJECT SLOT=1` | Unwind a lane until the ACE slot reads empty. |
| `ACE_RECALIBRATE SLOT=1` | Clear a lane's remembered length (`SLOT=0` = all). Next Load recalibrates. |
| `ACE_FEED SLOT=1 LENGTH=25` | Feed a fixed amount past the hall sensor. |
| `ACE_RETRACT SLOT=1 LENGTH=100` | Fixed pull-back (park adjustment). |
| `ACE_RFID_RESCAN SLOT=1` | Rotate the spool past the RFID reader to re-detect it. |
| `ACE_SET_SLOT SLOT=1 TYPE=PLA COLOR=00FF00` | Manual type/color pick (see Known limits). |
| `ACE_DRYER_START TEMP=45 MINUTES=60` | Start the ACE dryer. |
| `ACE_DRYER_STOP` | Stop the ACE dryer. |
| `ACE_PURGE` | Direct trash/purge with heat kept on. |

Settings live in `ace.cfg` (serial device, feed speeds, park
length, purge amounts, feed assist on/off). The defaults are the
values proven on the test printer; `park_length: 1000` is how far
behind the hall sensor a swapped-out lane parks, past the adapter
merge.

## Remove / rollback

Printer idle:

```sh
./remove.sh
sudo systemctl restart klipper
```

`remove.sh` backs up `printer.cfg`, removes the `[include ace.cfg]`
line, and deletes `ace.py`/`ace.cfg`. To fully roll back, also
restore your timestamped `printer.cfg` backup (and the Spoolman Box
includes / `saved_variables.cfg` if you changed them), remove
`ace.html` from the Fluidd web root, reconnect the Boxes, and turn
Box mode back on.

## Troubleshooting

- **ACE not connected:** ACE powered? USB plugged in? Send
  `ACE_OFF` then `ACE_ON`. The add-on retries the USB connection
  automatically while ACE mode is on.
- **Klipper will not start after install:** check `[include
  ace.cfg]` is with the other includes near the top of
  `printer.cfg`, not after the SAVE_CONFIG block. Check `pyserial`
  is installed in `klippy-env`. Your timestamped `printer.cfg`
  backup restores the stock setup.
- **Duplicate `T0`–`T3` / Box macros fighting:** Box mode is still
  on, or the Spoolman Box includes are still enabled. See install
  steps 1 and 3.
- **Load never reaches the hall sensor:** check the filament tail
  is in the ACE outlet and the tube path is connected end to end,
  then recalibrate that lane.
- **New color does not purge out on a swap:** make sure feed assist
  is on (`feed_assist: 1` in `ace.cfg`) — the extruder alone may
  not pull a high-drag lane through the adapter and tube.
- **Filament runout pause at print start:** the first lane should
  load before print start automatically. Make sure ACE mode is ON
  (`ACE_ON`) before sending the print.

## Known limits

- ACE Pro (first generation) only. ACE 2 Pro is not supported by
  this add-on; its RS-485 connection is still research — see
  [ADAPTER.md](ADAPTER.md).
- Manual type/color for non-RFID spools: `ACE_SET_SLOT` sends the
  pick to the ACE, but on the tested firmware it did not stick.
  RFID-detected spools display correctly.
- The stock printer touchscreen does not show ACE slots/colors;
  use the ACE page at `http://<printer-ip>/ace.html`.
- Tested on one Plus 4 with stock firmware. Other firmware
  versions may behave differently — keep backups and test
  supervised.

## Files

- `ace.py` — Klipper extra (the driver; goes in
  `klippy/extras/`).
- `ace.cfg` — settings and G-code macros (goes in the config
  folder, included from `printer.cfg`).
- `ace.html` — ACE web page (goes in the Fluidd web root).
- `install.sh` / `remove.sh` — installer and remover, run on the
  printer.
- `test_mock.py` — offline mock tests for the driver logic
  (`python3 test_mock.py`, no printer needed).
- `ADAPTER.md` — adapter/connection build: proven USB route, QIDI
  USB adapter board findings, safety rules, ACE 2 Pro research.
- `ACE_Pro_Test_Cable_Guide.pdf` — cable guide PDF: parts list,
  wiring, and meter tests for hooking up the adapter cable.
