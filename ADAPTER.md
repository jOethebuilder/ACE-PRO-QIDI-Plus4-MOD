# Adapter / connection build

How the ACE connects to the QIDI Plus 4 in this mod, what is
proven, and what is still research. Read this before wiring
anything.

## Proven route: ACE Pro (gen 1) by USB

This is the connection the working two-color print used:

- Anycubic **ACE Pro, first generation** (plain USB serial, its own
  power supply).
- USB cable from the ACE Pro to the printer, either:
  - through the **QIDI USB adapter** that came with the QIDI Box
    setup, using its spare female USB-A port, or
  - straight into a free USB port on the printer.
- Filament tubes from the ACE outlets to the printer's filament
  adapter/hub, then to the toolhead. Swapped-out lanes park back
  past the adapter merge (see `park_length` in `ace.cfg`), not all
  the way back to the ACE.
- QIDI Boxes unhooked and Box mode / auto-reload OFF before the
  ACE drives filament (see the install steps in
  [README.md](README.md)).

No custom cable is needed for this route, and no firmware is
flashed on the ACE or the printer.

## The QIDI USB adapter board

Findings from inspecting the board (labelled by confidence):

- **Confirmed:** it is a USB hub (it enumerates as a generic USB
  hub on a PC). It plugs into the printer's top USB port and
  provides a spare female USB-A port plus an 8-pin connector for a
  QIDI Box.
- **Confirmed from board markings/photos:** the 8-pin pads are
  DP, DM, GND, GND, and four not-connected pads. There is **no
  VCC / 5 V** on the 8-pin.
- Because the 8-pin has no power wire, it cannot power a
  converter. Anything that needs powered conversion must use a
  real USB port instead.

## Safety rules for any adapter/cable work

- Do not wire anything to the QIDI USB adapter board or the Box
  cables, and do not swap QIDI and ACE cables just because the
  plugs look alike.
- Do not plug an ACE cable from another printer into the Plus 4 or
  a PC to "see what happens", and do not cut or probe a cable by
  pin position. Confirm pinouts with a meter and a clear photo of
  the socket (latch side visible) first.
- Never connect a VCC / 5 V pin between units that have their own
  power supplies.
- Power the printer off before plugging/unplugging adapter
  hardware. First connection test is read-only status: no feeding,
  no dryer.
- Back up stock configs before changing anything, and keep the
  stock Box setup restorable (rollback steps are in README.md).

## ACE 2 Pro: research only, not supported yet

The ACE 2 Pro is a different unit from the ACE Pro and this
add-on does **not** drive it. Notes so far, labelled honestly:

- **Unverified on our unit:** third-party projects report the
  ACE 2 Pro uses RS-485 with a protobuf protocol at 230400 baud
  through its 6-pin connector, via a USB-to-RS485 adapter
  (CH340-based adapters are reported as community-validated).
- **Reported 6-pin signals:** D+, D-, GND, 5 V, and two
  not-connected pins. The adapter's GND goes to GND and A/B go to
  D+/D- (swap A/B if commands time out). The adapter VCC / ACE 5 V
  pin is **never connected**.
- **Unresolved conflict:** one project reports a plain
  USB-to-RS485 adapter works; another reports a self-built cable
  will not work and a manufacturer RS485-to-USB conversion cable
  is required. This is not settled until tested on the actual
  unit, meter first, read-only status first, printer not involved
  in the first test.
- The ACE 2 Pro cannot use the QIDI 8-pin: RS-485 needs a powered
  converter and the 8-pin has no power wire (above). With the
  Boxes removed, a converter would plug into the QIDI adapter's
  spare USB-A (it is a hub) or another free printer USB port.
  Nothing is wired to the QIDI side.

## Custom test cables

A custom ACE test cable (adapter connector to USB, or to the QIDI
8-pin) was designed on paper during research but was **not built
or verified**, and the proven USB route above made it unnecessary
for the ACE Pro. Do not treat any custom-cable pinout as proven:
verify every pin with continuity/voltage meter tests before
connecting power, and stop if a reading does not match what you
expect.

## References

- Anycubic ACE 2 Pro compatibility guide:
  https://wiki.anycubic.com/en/fdm-3d-printer/ace-2-pro/compatibility-guide-for-other-models
- ACELink (standalone ACE controller, GPL-3.0; facts summarised
  here, no code copied): https://github.com/Tareku99/acelink
