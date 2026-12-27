# Adapter / connection build

How the ACE connects to the QIDI Plus 4 in this mod, what is
proven, and what is still research. Read this before wiring
anything.

**[ACE Pro Test Cable Guide (PDF)](ACE_Pro_Test_Cable_Guide.pdf)**
— parts list, wiring, and meter tests for hooking up the
adapter cable.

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

## Custom test cable guide (plan only, not built or verified)

Full parts/wiring/meter detail from the ACE Pro Test Cable Guide
(revised 2026-11-28). Nothing here was built, bought, or plugged
in; the proven USB route above needs no custom cable. Pinouts are
reported by the sources at the end, not verified on the actual
units. The meter tests are the verification. Do not skip them.

### Read first

- VCC (pin 3 on the Molex 2x2) is the power position. **Never
  wire it.** Wire only D+, D-, and GND. The ACE has its own power
  supply.
- This route needs a stock Anycubic ACE cable (6-pin to 4-pin);
  the Molex 2x2 plugs onto its 4-pin end. A cable from another
  printer is not verified to be wired like an ACE Pro cable.
- Do not cut a stock cable, and do not plug anything into the
  ACE's lower 4-pin socket (function unknown, may be power).
- Power the printer off before plugging anything into the QIDI
  adapter. First test is read-only: no feeding, no drying.

### Parts list

Order by part number, not by the words male/female (see naming
warning below).

| # | Item | Part number | Qty | Notes / status |
|---|---|---|---|---|
| 1 | Stock Anycubic ACE cable, 6-pin to 4-pin, a spare | Anycubic | 1 | Molex 2x2 plugs onto its 4-pin end. Not verified that another printer's cable is wired the same. |
| 2 | Molex 2x2 (4-pin) adapter connector, metal pins inside a recessed housing | Micro-Fit 3.0 plug housing 2x2, Molex 43020-0400, with 3 male crimp terminals (43031 series) | 1 + 4 | NOT verified: part numbers and 3.0 mm pitch. Easier: (a) cut a 4-pin Molex ACE extension cable and reuse its end, or (b) buy the multiACE kit (USB terminal + Molex 2x2, about EUR 22). |
| 3 | USB terminal adapter: USB-A plug to screw terminals (VCC/5V, D-, D+, GND) | generic | 1 | Cable A. Use D+, D-, GND only. Not needed with the multiACE kit. |
| 4 | QIDI 8-pin female plug: Micro-Fit 3.0 receptacle housing, 2x4 | Molex 43025-0800 + 43030-series female terminals | 1 + 10 | Cable B. Housing number confirmed (RS Components, element14). Confirm terminal dash number for your wire gauge. |
| 5 | OPTIONAL shortcut for item 4: QIDI "8P-4P Signal Cable" | QIDI 8P-4P | 1 | Already has the 8-pin plug crimped; cut off its 4-pin end. About $4.99 when seen; stock varies. |
| 6 | Wire 22-24 AWG: green, white, black | any | 2 m | USB colours: green D+, white D-, black GND. Colours vary; identify pins by position. |
| 7 | Crimp tool for Micro-Fit 3.0 open-barrel terminals | check vs terminals | 1 | Dupont or JST crimpers will not fit. |
| 8 | Multimeter: continuity buzzer, DC volts, fine probe tips | any | 1 | Thin probes so you never bridge two pins. |
| 9 | Heat shrink, labels, magnifier or phone macro camera | any | 1 set | |
| 10 | LATER, ACE 2 Pro: USB-RS485 adapter, CH340-based, GND / A / B terminals | no model verified | 1 | CH340 adapters reported community-validated. ACE 2 Pro cannot use the 8-pin (RS-485 needs a powered converter). |

Alternative: 6-pin plug straight onto the ACE (see below).

| Item | Part number | Qty | Notes |
|---|---|---|---|
| Micro-Fit 3.0 receptacle housing, 2x3 (6 circuits) | Molex 43025-0600 | 1 | Series confirmed; confirm the -0600 number on the seller page. |
| Female crimp terminals (same as item 4) | Molex 43030 series | 3+ | Only 3 wires; the 5V cavity stays empty. |

Pitch is 3.0 mm across the Micro-Fit 3.0 family (8-pin spans
9.0 mm outer centres, 6-pin 6.0 mm). Measure your connectors
before ordering.

### Wiring

Faces are drawn looking at the mating face with the latch up. The
4-pin cable plug and the adapter are mirror images. Pin numbers
1-4 are the multiACE guide's numbering: D+ and D- on the top row,
GND bottom-left, bottom-right (pin 3) is VCC: never wire it.

| Cable | From | Wire | To (Molex 2x2 adapter) | Notes |
|---|---|---|---|---|
| A | USB terminal D+ | green | pin 2 (top-left) | PC pre-test |
| A | USB terminal D- | white | pin 1 (top-right) | |
| A | USB terminal GND | black | pin 4 (bottom-left) | |
| A | USB terminal VCC / 5V | NO WIRE | pin 3 stays EMPTY | Never wire VCC |
| B | QIDI plug DP (bottom-left hole) | green | pin 2 (top-left) | Through the QIDI adapter |
| B | QIDI plug DM (top-left hole) | white | pin 1 (top-right) | DP/DM unverified; a swap is harmless. |
| B | QIDI plug GND (bottom, 2nd hole) | black | pin 4 (bottom-left) | The 3rd bottom hole is also GND: leave it empty. |
| B | other 5 QIDI cavities | none | none | EMPTY, no terminals |
| C (later) | USB-RS485 adapter GND | black | ACE 2 Pro GND | RS-485 on the same pins |
| C (later) | adapter A and B | green / white | D+ and D- | Swap if commands time out. Adapter VCC unused. |

USB-A pin numbers (if you build the USB end yourself): D+ pin 3,
D- pin 2, GND pin 4, VBUS / 5V pin 1 leave unconnected on both
sides.

If the ACE is not detected: power everything off, swap the white
and green wires, try once more. A D+/D- swap is harmless. GND on
the VCC pin is not.

Naming warning: some projects name a connector by its plastic
housing (a "male plug" housing sticks out with metal sockets
inside; a "female" connector is recessed with metal pins), while
parts lists often name by contacts, the opposite. The ACE's 6-pin
socket is a pins-in-a-shroud socket; the cable's 4-pin plug is a
receptacle with sockets inside, so the adapter must be the
recessed, pins-inside type (item 2). Order by part number.

### Alternative: 6-pin plug straight onto the ACE

This replaces the stock cable: a 6-pin plug goes onto the ACE and
the USB end is wired as before. Its pin layout (D-, D+, an unused
power position, GND) matches the ACELink pinout mirrored, so two
sources agree. Parts: 43025-0600 above. Use the Stage 7 meter
checks before wiring it, since it is probed on the ACE socket
directly.

### Meter tests

Use continuity (beep) or DC volts (20 V range). Write each
reading down. Stop if anything does not match.

Stage 1: QIDI adapter pre-check (before building/installing).
Source: board photos and silkscreen; no QIDI document found for
this adapter board.

| # | Do | Expect |
|---|---|---|
| 1.1 | Look at the 8-pin: pins inside a shroud, or recessed contacts? | Pins = male header, so you need the 43025 receptacle |
| 1.2 | Measure pin spacing, centre to centre | 3.0 mm, rows 3.0 mm apart |
| 1.3 | Adapter UNPOWERED. Continuity: each pad labelled GND to the plug pad labelled G | Beeps for both GND pads |
| 1.4 | Same, each pad labelled NC to G | No beep |
| 1.5 | Continuity: plug pad labelled V (5V) to every 8-pin pad | No beep (a brief tick while capacitors charge is fine) |
| 1.6 | Adapter USB-A into a PC, nothing else plugged in. Voltage V pad to G pad | About 5 V |
| 1.7 | Same, each of the 8 header pins to G | No pin near 5 V (data pins may show up to about 3.3 V) |
| 1.8 | Write down which header cavity each GND, DP, DM pad lands in; compare with DM hole 5, DP hole 4, GND holes 2 and 3 | They agree, or note the difference |

The meter cannot tell DP from DM; pick from the silkscreen. If
the ACE is not detected later, swapping them is harmless.

Stage 2: stock cable continuity map (cable unplugged from
everything, nothing powered). 4-pin plug face (latch up, looking
into the sockets): D- top-left, D+ top-right, power position
bottom-left, GND bottom-right.

| # | Do | Expect |
|---|---|---|
| 2.1 | Touch the 4-pin plug's D- position; find which 6-pin plug position it beeps to | 6-pin plug top-left (latch up, facing the plug) |
| 2.2 | Same for D+ | 6-pin plug top-middle |
| 2.3 | Same for GND | 6-pin plug bottom-middle |
| 2.4 | Same for the power position (bottom-left of the 4-pin) | Bottom-left of the 6-pin, or no beep. Note it; never wired. |
| 2.5 | Check no two of D-, D+, GND beep to each other | No beep |

If these do not match, stop. This also tells whether another
printer's cable is wired like the reported stock cable.

Stage 3: finished adapter (not connected to anything).

| # | Do | Expect |
|---|---|---|
| 3.1 | Cable A: continuity USB terminal D+ to Molex pin 2, D- to pin 1, GND to pin 4 | Each beeps to its own pin only |
| 3.2 | Cable B: continuity QIDI plug DP to Molex pin 2, DM to pin 1, GND to pin 4 | Each beeps to its own pin only |
| 3.3 | Between D+ and D-, D+ and GND, D- and GND | No beep |
| 3.4 | Look into the Molex 2x2: terminals only in pins 1, 2, 4; pin 3 (VCC) EMPTY; USB terminal VCC has no wire | Yes |

Stage 4: powered check (ACE ON; adapter on the stock cable's
4-pin end; stock cable's 6-pin end on the ACE; USB end loose and
touching nothing).

| # | Do | Expect |
|---|---|---|
| 4.1 | Red on the D+ wire, black on the GND wire | Estimate: 0 to about 3.6 V |
| 4.2 | Red on the D- wire, black on the GND wire | Estimate: 0 to about 3.6 V |

Stop and unplug if either reading is NEGATIVE or near 5 V. These
limits are an estimate from normal USB levels, not ACE docs.

Stage 5: first connection, Cable A (read-only).

| # | Do | Expect |
|---|---|---|
| 5.1 | Plug the USB-A into a PC with the ACE powered and the chain connected | |
| 5.2 | Watch for a new device | Note its name; what the ACE Pro shows up as is unverified here |
| 5.3 | Read status only with a suitable tool. Do NOT feed or dry. | Status shown |
| 5.4 | Nothing appears | Power off, swap D+ and D-, try once more |

Stage 6: Cable B through the QIDI adapter.

| # | Do | Expect |
|---|---|---|
| 6.1 | Repeat Stages 1 to 4 for Cable B | All pass |
| 6.2 | Printer off. Plug the adapter's USB-A into a PC (Boxes not connected); confirm a Generic USB Hub appears | Hub appears |
| 6.3 | Plug Cable B's 8-pin into the adapter and the Molex 2x2 into the stock cable | ACE shows up behind the hub |

Stage 7: only for the 6-pin direct route (ACE ON, nothing plugged
into the 6-pin socket). Source: ACELink pinout.

| # | Do | Expect |
|---|---|---|
| 7.1 | Red on the pin ACELink calls 5V, black on GND | About +5 V. Negative = swapped. 0 V = wrong pins, STOP |
| 7.2 | Red on D+ then D-, black on GND | Estimate: 0 to about 3.6 V. Never 5 V |
| 7.3 | Red on each NC pin, black on GND | About 0 V |
| 7.4 | ACE OFF and unplugged: continuity D+ to D-, and 5V to GND | No beep |

Stop list: stop if any reading does not match its Expect column;
a data wire reads negative or near 5 V; anything gets warm; the
PC does not recognise the adapter hub; you are about to wire pin
3 (VCC) or the ACE 5V pin.

### Sources and what is not verified

- multiACE cable guide: Molex 2x2 face pins 1 D-, 2 D+, 3 VCC
  (never wire), 4 GND; green, black, white wires to a USB
  terminal.
- ACEPRO README (github.com/justinh-rahb/ACEPRO): stock cable
  6-pin to 4-pin; 4-pin adapter and 6-pin plug faces; wire only
  D+, D-, GND; identify pins by position; ACE 2 Pro needs the
  RS-485 conversion cable, not a self-built cable.
- ACELink README (GPL-3.0; facts only, no code copied): 6-pin
  pinout, both models share the 6-pin signal connector.
- Anycubic wiki, ACE Pro connection diagnostics: 6-pin cable end
  at the ACE, 4-pin end at the printer.
- Molex 43025-0800: RS Components / Octopart listings; Molex
  43025 documentation (mates with 43020 plugs and 43045 headers).
- USB-A pinout and wire colours: standard references. QIDI:
  wiki.qidi3d.com QIDI Box Plus4 page and the 8P-4P Signal Cable
  page.

Not verified: whether another printer's cable is wired like an
ACE Pro stock cable; part numbers 43020-0400, 43031, and
43025-0600 and the 3.0 mm pitch of the 2x2; the adapter 8-pin
gender; which QIDI cavity is DP and which is DM; whether the
ACE Pro needs host 5V to be detected; what the ACE's lower 4-pin
socket does; the voltage ranges (estimates); the VCC position's
voltage (never measured).
