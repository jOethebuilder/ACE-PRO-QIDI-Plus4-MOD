# ACE Pro (gen 1) Klipper extra for QIDI Plus4. Add-on, not firmware.
# Proven on the test unit's ACE Pro fw V1.3.863 (VID 28E9 PID 018A), 2026-12/26:
# USB CDC 115200, frame FF AA|len LE|JSON|CRC16 LE|FE,
# feed_filament/unwind_filament/drying, drying_stop NO params field,
# keepalive get_status 1s (ACE resets USB after ~4-5s idle),
# after every feed/unwind chunk wait/poll ACE+slot back to ready
# before next chunk/declaring done (the test printer lane4 2026-12-26:
# calculated length/speed wait ended while ACE still feeding, so
# next chunk could interrupt/replace it and claimed mm != actual;
# reply code logged for every move),
# eject = one long unwind, poll slot, stop_unwind_filament on empty,
# no extra pull (spool rolled a bit after stop; extra pull removed).
# RFID: detected spool reports sku/type/color; refresh_filament_info
# is InvalidCommand on the test unit's fw, rescan = rotate spool 500mm fwd/back.
# Manual set_filament_info forms replied success but did not stick on
# the test unit's ACE; all known forms are tried in order with readback logging.
# Load: feed to hall_filament_width_sensor Diameter > 0.5 (QIDI's own
# threshold, capital D), stop_feed_filament, record per-slot length in
# save_variables (config slotN_length fallback), later loads feed
# remembered minus margin fast then creep, but remembered length
# is NOT a cap: if tail was pulled farther back (gate/adapter),
# keep feeding in chunks until hall trips, generous max, and
# update remembered length from actual fed distance.
# Length semantics (separate, never mixed): gate_length =
# ACE gate -> hall, recorded ONLY on a load starting at_gate;
# park_length = fixed unwind AFTER hall clears on unload, tail
# ends park_length (+ <=25mm clear overshoot) behind hall, past
# adapter merge; park_feed = actual mm fed on a parked load,
# diagnostic only, never overwrites gate_length. Legacy
# ace_slotN_length mixed gate/merge/parked actual (lane3 425
# merge->hall vs lane4 1275, the maintainer 2026-12-26 tails wrong), so it
# is NOT migrated as gate_length; gate recalibrates from gate.
# Per-slot filament position state: at_gate / parked (behind hall) /
# loaded. Load then ACE-feeds extra_to_extruder (default 100 mm,
# the test unit's 2026-12-26 the test printer test: 4x25 mm past hall got tip to gears,
# ACE freewheels while extruding) to the extruder gears, with a
# slow extruder E pull queued while ACE feeds (Cube 2026-12-26:
# lane4 sat farther back, ACE extra alone slipped, tan tip stopped
# short of gears, slicer flush spun empty and tan never purged).
# E pull only when can_extrude (cold load = ACE only, purge later).
# Slicer-block T load also runs our own direct trash/purge
# purge_length 125 after ACE load, before slicer flush: feed
# enough on purge at beginning and mid-print (the maintainer 2026-12-26),
# do not rely on slicer flush alone to prove new color moving.
# Division (the maintainer 2026-12-26): this script does Box/ACE work only --
# ACE retraction/unwind old lane, color swap, ACE load new lane.
# QIDI stock pieces do cutting/docking/purging with heat kept on:
# standalone ACE_LOAD/ACE_UNLOAD/ACE_CHANGE call them once around
# the ACE movement. Slicer T0-T3 passes STOCK=0: inside a QIDI
# change_filament_gcode block (TOOL_CHANGE_START/CUT_FILAMENT/
# UNLOAD_Tn seen) that means ACE only, no double cut/purge, slicer
# flushes. But initial T at print start has NO cut block before it
# (Cube.gcode 2026-12-26: PRINT_START then T2, lane4 still uncut in
# gears, unwind failed, print cancelled), so T with no change block
# active does the full direct cut/trash/purge change, heat on.
# Slicer Box commands CUT_FILAMENT/UNLOAD_T0-3/TOOL_CHANGE_START/
# END/CLEAR_FLUSH/CLEAR_OOZE/UNLOAD_FILAMENT/ACTIVATE_SPOOL_FOR_TOOL
# are mapped in ace.cfg to ACE/direct/no-op. Sensor guard
# (Cube reprint 2026-12-26): PRINT_START enables hall runout,
# initial T had no slicer DISABLE_ALL_SENSOR, lane tail passing
# hall queued false runout PAUSE after new lane loaded. So
# initial/manual/standalone ACE movement runs DISABLE_ALL_SENSOR
# first, ENABLE_ALL_SENSOR only after successful load/change;
# unload/eject/error leave sensors disabled. Inside slicer
# change block slicer already disables/enables, guard stays out.
# Print start with nothing loaded (Cube 2026-12-26): PRINT_START
# ENABLE_ALL_SENSOR ran before initial T, hall empty, runout PAUSE
# before any ACE load. So ACTIVATE_SPOOL_FOR_TOOL T=n (runs before
# PRINT_START, like stock Box load) loads lane n+1 first: full
# cut/trash/purge change if XYZ homed; if unhomed, ACE load only
# (sensors off/on, hall present for PRINT_START) and purge is
# pending until initial T after PRINT_START homes/heats. Already
# loaded lane and ACE-off are no-ops. Other lane loaded unhomed
# defers to initial T (hall sees old filament, no runout).
# MOVE_TO_TRASH stays
# stock (_CG28 conditional home, no-op when homed mid-print, then
# direct trash moves); overriding it in ace.cfg halts Klipper
# because ace.cfg loads before stock macros. Reloading parked slot
# creeps only; changing slot unwinds old slot to ACE gate first.
# State persists
# in save_variables (ace_slotN_state). Enabled-but-disconnected ACE
# auto-retries connecting (power order must not matter).
# QIDI Klipper fork / Python 3.7 safe: no f-strings, walrus, dataclasses.
import json, struct, threading, time

BAUD = 115200
KEEPALIVE_S = 1.0
FAN_SPEED = 7000
MAX_TEMP_C = 55
RFID_ROTATE_MM = 500
RFID_ROTATE_SPEED = 50
RFID_ROTATE_ROUNDS = 2

def crc16(buf):
    crc = 0xFFFF
    for byte in buf:
        data = byte ^ (crc & 0xFF)
        data ^= (data & 0x0F) << 4
        crc = (((data << 8) | (crc >> 8)) ^ (data >> 4) ^ (data << 3)) & 0xFFFF
    return crc

def build_frame(rid, method, params=None):
    obj = {"id": rid, "method": method}
    if params is not None:  # drying_stop: NO params field (stock form)
        obj["params"] = params
    payload = json.dumps(obj, separators=(",", ":")).encode()
    return (b"\xff\xaa" + struct.pack("<H", len(payload)) + payload
            + struct.pack("<H", crc16(payload)) + b"\xfe")

def parse_frames(buffer):
    frames, i = [], 0
    while True:
        start = buffer.find(b"\xff\xaa", i)
        if start < 0 or len(buffer) - start < 4:
            break
        size = struct.unpack("<H", buffer[start+2:start+4])[0]
        end = start + 4 + size + 3
        if len(buffer) < end:
            break
        frame, payload = buffer[start:end], buffer[start+4:start+4+size]
        got = struct.unpack("<H", frame[4+size:6+size])[0]
        parsed = None
        if frame[-1] == 0xFE and crc16(payload) == got:
            try:
                parsed = json.loads(payload.decode())
            except Exception:
                parsed = None
        frames.append(parsed)
        i = end
    return frames

class AceClient:
    """Serial + keepalive thread; all traffic lock-serialized.

    EIO/USB drop: close, reopen via reconnect callable (up to 5 tries),
    retry the command. Keepalive survives drops instead of dying.
    """
    def __init__(self, ser, reconnect=None, log=None):
        self.ser = ser
        self.reconnect = reconnect
        self.log = log or (lambda msg: None)
        self.lock = threading.Lock()
        self.rid = 0
        self.last_traffic = time.monotonic()
        self.latest_status = None
        self.dead = None
        self._stop = threading.Event()
        self._thread = None

    def call(self, method, params=None, timeout=5.0):
        with self.lock:
            for attempt in range(3):
                self.rid += 1
                rid = self.rid
                try:
                    self.ser.reset_input_buffer()
                    self.ser.write(build_frame(rid, method, params))
                    self.ser.flush()
                    deadline = time.monotonic() + timeout
                    buffer = b""
                    while time.monotonic() < deadline:
                        chunk = self.ser.read(256)
                        if chunk:
                            buffer += chunk
                            for parsed in parse_frames(buffer):
                                if parsed and parsed.get("id") == rid:
                                    if method == "get_status":
                                        self.latest_status = parsed
                                    self.dead = None
                                    return parsed
                    return None
                except OSError as e:
                    if attempt == 2 or not self.reconnect:
                        self.dead = str(e)
                        raise
                    self.log("ACE USB dropped (%s). Reconnecting..." % e)
                    try:
                        self.ser.close()
                    except Exception:
                        pass
                    time.sleep(1.0)
                    new_ser = None
                    for _ in range(5):
                        try:
                            new_ser = self.reconnect()
                        except Exception:
                            new_ser = None
                        if new_ser is not None:
                            break
                        time.sleep(1.0)
                    if new_ser is None:
                        self.dead = str(e)
                        raise
                    self.ser = new_ser
                    self.log("ACE reconnected. Retrying command...")
                finally:
                    self.last_traffic = time.monotonic()

    def _keepalive(self):
        while not self._stop.wait(0.2):
            if time.monotonic() - self.last_traffic < KEEPALIVE_S:
                continue
            try:
                self.call("get_status", timeout=2.0)
            except OSError as e:
                self.dead = str(e)
                self.last_traffic = time.monotonic()

    def start(self):
        self._thread = threading.Thread(target=self._keepalive, daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        try:
            self.ser.close()
        except Exception:
            pass

def _ok(reply):
    return bool(reply and reply.get("code") == 0)

def _slots(reply):
    return ((reply or {}).get("result") or {}).get("slots") or []

def _slot(reply, index):
    slots = _slots(reply)
    return slots[index] if index < len(slots) else {}

def _slot_state(reply, index):
    return _slot(reply, index).get("status")

def _rfid_state(slot):
    for key in ("rfid", "rfid_state", "rfid_status", "tag_state",
                "rfid_code"):
        if key in slot:
            try:
                return int(slot[key])
            except (TypeError, ValueError):
                return slot[key]
    return None

def _rgb(slot):
    color = slot.get("color") or []
    if len(color) < 3:
        return [0, 0, 0]
    return [int(x) & 255 for x in color[:3]]

def _rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(int(x) & 255 for x in rgb[:3])

def detected_by_ace(slot):
    """True only when ACE RFID itself read type+color for a loaded slot."""
    return (slot.get("status") != "empty"
            and _rfid_state(slot) == 2
            and bool((slot.get("type") or "").strip())
            and len(slot.get("color") or []) >= 3)

def ace_color_hex(slot):
    """Reported color hex, or None when no color was reported.

    ACE sends [0,0,0] for real black and for unknown. Black counts
    only with a type present or RFID recognized; otherwise unknown.
    """
    if slot.get("status") == "empty":
        return None
    if len(slot.get("color") or []) < 3:
        return None
    rgb = _rgb(slot)
    if rgb == [0, 0, 0] and not (slot.get("type") or "").strip() \
            and _rfid_state(slot) != 2:
        return None
    return _rgb_hex(rgb)

def _describe(reply, index):
    s = _slot(reply, index)
    return ("slot %d: status=%s sku=%s type=%s color=%s rfid=%s "
            "detected=%s" % (index + 1, s.get("status"),
                             s.get("sku") or "-", s.get("type") or "-",
                             ace_color_hex(s) or "no color reported",
                             _rfid_state(s), detected_by_ace(s)))

def setter_forms(index, ftype, rgb):
    """set_filament_info forms in order; none stuck on the test unit's ACE yet."""
    r, g, b = (list(rgb) + [0, 0, 0])[:3]
    return [
        ("form 1 list",
         {"index": index, "type": ftype, "color": [r, g, b]}),
        ("form 2 Rinkhals id+RGB dict",
         {"id": 0, "index": index, "type": ftype,
          "color": {"R": r, "G": g, "B": b}}),
        ("form 3 RGB dict",
         {"index": index, "type": ftype,
          "color": {"R": r, "G": g, "B": b}}),
        ("form 4 id+list",
         {"id": 0, "index": index, "type": ftype, "color": [r, g, b]}),
    ]

class Ace:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object("gcode")
        self.serial_path = config.get("serial", "/dev/ttyACM0")
        self.length = config.getint("load_length", 700, minval=10,
                                    maxval=5000)
        self.cal_length = config.getint("calibration_length", 3000,
                                        minval=100, maxval=5000)
        self.feed_speed = config.getint("feed_speed", 50, minval=5,
                                        maxval=100)
        self.creep_speed = config.getint("creep_speed", 10, minval=1,
                                         maxval=50)
        self.margin = config.getint("load_margin", 100, minval=0,
                                    maxval=1000)
        self.extra = config.getint("extra_to_extruder", 100, minval=0,
                                   maxval=500)
        # Slow extruder pull while ACE extra-feeds: gears grab tip
        # as it arrives instead of ACE pushing alone against slip.
        # 30mm at 180mm/min = 3mm/s over the 10s extra feed.
        self.extra_pull = config.getint(
            "extra_pull_length", 30, minval=0, maxval=200)
        self.extra_pull_feedrate = config.getint(
            "extra_pull_feedrate", 180, minval=10, maxval=600)
        # Direct cutter/trash moves in this script (the maintainer
        # 2026-12-26): stock MULTI_COLOR_CUT_FILAMENT/MOVE_TO_TRASH
        # homed/probed (bed-level behaviour, no proven cut) with
        # Box off, and M603/M604 cool to S-100. So use exact M603/
        # M604 cutter/trash/purge positions directly, no _CG28/G28/
        # bed mesh, M104/M109 target held, never lowered.
        self.stock_temp = config.getint("stock_temp", 220,
                                        minval=0, maxval=350)
        # Purge to clear colors (the maintainer 2026-12-26, do not
        # underpurge): QIDI slicer sample flush_volumes_vector
        # 140 mm3 = ~58 mm of 1.75 filament, change-gcode base
        # flush 65.5 mm. Stock M604 load purge E5+E120=125 mm
        # (~300 mm3) and M603 fragment E5+E50=55 mm are above
        # that; keep stock amounts, configurable here.
        self.purge_length = config.getint(
            "purge_length", 125, minval=10, maxval=500)
        self.unload_purge_length = config.getint(
            "unload_purge_length", 55, minval=0, maxval=500)
        self.park = config.getint("park_length", 1000, minval=0,
                                  maxval=1000)
        # Feed assist (all lanes, the maintainer 2026-12-26): stock gen1
        # start_feed_assist/stop_feed_assist {index} only
        # (ValgACE/ACEPRO/multiACE + ace_proto StartFeedAssist).
        # Armed on loaded lane for purge+print so ACE buffer
        # motor feeds as extruder pulls; without it extruder
        # alone pulls through ACE/adapter/tube and lane4
        # starved (tan barely purged/printed). Disarmed before
        # cut/unload/eject/retract/manual moves.
        self.feed_assist = config.getint(
            "feed_assist", 1, minval=0, maxval=1)
        self.eject_length = config.getint("eject_length", 3000,
                                          minval=100, maxval=5000)
        self.eject_speed = config.getint("eject_speed", 50, minval=5,
                                         maxval=100)
        self.poll_s = 0.5
        self.gate_lengths = {}
        self.park_feed_lengths = {}
        for i in range(4):
            val = config.getint("slot%d_gate_length" % (i + 1), 0,
                                minval=0, maxval=5000)
            if val:
                self.gate_lengths[i] = val
        self.client = None
        self.enabled = False
        self.loaded_slot = -1
        self.assist_slot = -1
        self._toolchange_active = False
        self._cut_done_slot = None
        self._sensors_disabled = False
        self._print_purge_pending = None
        self.slot_states = dict((i, "at_gate") for i in range(4))
        self._retry_stop = threading.Event()
        self._retry_thread = None
        self.printer.register_event_handler("klippy:connect",
                                            self._connect)
        self.printer.register_event_handler("klippy:disconnect",
                                            self._disconnect)
        for name, fn, desc in [
            ("ACE_CMD_ON", self.cmd_on, "ACE mode on"),
            ("ACE_CMD_OFF", self.cmd_off, "ACE mode off"),
            ("ACE_CMD_LOAD", self.cmd_load,
             "ACE_CMD_LOAD SLOT=1 [LENGTH=700]"),
            ("ACE_CMD_UNLOAD", self.cmd_unload,
             "ACE_CMD_UNLOAD SLOT=1 [LENGTH=700]"),
            ("ACE_CMD_FEED", self.cmd_feed,
             "ACE_CMD_FEED SLOT=1 LENGTH=25 (feed past hall)"),
            ("ACE_CMD_RETRACT", self.cmd_retract,
             "ACE_CMD_RETRACT SLOT=1 LENGTH=100 fixed pull-back"),
            ("ACE_CMD_EJECT", self.cmd_eject, "ACE_CMD_EJECT SLOT=1"),
            ("ACE_CMD_RFID_RESCAN", self.cmd_rfid_rescan,
             "ACE_CMD_RFID_RESCAN SLOT=1"),
            ("ACE_CMD_SET_SLOT", self.cmd_set_slot,
             "ACE_CMD_SET_SLOT SLOT=1 TYPE=PLA COLOR=00FF00 [FORCE=1]"),
            ("ACE_CMD_DRYER_START", self.cmd_dryer_start,
             "ACE_CMD_DRYER_START TEMP=45 MINUTES=60"),
            ("ACE_CMD_DRYER_STOP", self.cmd_dryer_stop,
             "Stop ACE dryer"),
            ("ACE_CMD_STATUS", self.cmd_status, "Show ACE status"),
            ("ACE_CMD_PURGE", self.cmd_purge,
             "ACE_CMD_PURGE [TEMP=220] heat-keep dock/purge"),
            ("ACE_CMD_CHANGE", self.cmd_change,
             "ACE_CMD_CHANGE SLOT=1"),
            ("ACE_CMD_SET_STATE", self.cmd_set_state,
             "ACE_CMD_SET_STATE SLOT=1 STATE=parked"),
            ("ACE_CMD_RECALIBRATE", self.cmd_recalibrate,
             "ACE_CMD_RECALIBRATE SLOT=1 (SLOT=0 = all)"),
            ("ACE_CMD_CUT", self.cmd_cut,
             "ACE_CMD_CUT SLOT=1 direct cutter only, heat on"),
            ("ACE_CMD_UNLOAD_GATE", self.cmd_unload_gate,
             "ACE_CMD_UNLOAD_GATE SLOT=1 ACE unwind to gate"),
            ("ACE_CMD_TOOL_CHANGE_START", self.cmd_tool_change_start,
             "Slicer toolchange block start"),
            ("ACE_CMD_TOOL_CHANGE_END", self.cmd_tool_change_end,
             "Slicer toolchange block end"),
            ("ACE_CMD_CLEAR_FLUSH", self.cmd_clear_flush,
             "Direct wipe at trash, no purge"),
            ("ACE_CMD_CLEAR_OOZE", self.cmd_clear_flush,
             "Direct wipe at trash, no purge"),
            ("ACE_CMD_TRASH", self.cmd_trash,
             "Direct trash dock (stock passthrough if ACE off)"),
            ("ACE_CMD_PRINT_TOOL", self.cmd_print_tool,
             "ACE_CMD_PRINT_TOOL T=0 initial lane load before PRINT_START"),
        ]:
            self.gcode.register_command(name, fn, desc=desc)

    # ---- connection ----
    def _open_serial(self):
        import serial
        return serial.Serial(self.serial_path, BAUD, timeout=0.2)

    def _connect(self):
        self._load_saved_state()
        if self.client and not self.client.dead:
            return True
        try:
            client = AceClient(
                self._open_serial(), reconnect=self._open_serial,
                log=self.gcode.respond_info)
            reply = client.call("get_status")
            if reply:
                self.client = client
                self.client.start()
                self._load_saved_state()
                self.gcode.respond_info(
                    "ACE Pro connected on %s" % self.serial_path)
                return True
            client.close()
            self.gcode.respond_info(
                "ACE Pro: no reply on %s (check USB)"
                % self.serial_path)
        except Exception as e:
            self.gcode.respond_info("ACE Pro not connected: %s" % e)
        self.client = None
        return False

    def _retry_loop(self):
        while not self._retry_stop.wait(5.0):
            if self.enabled and (not self.client or self.client.dead):
                if self.client:
                    self.client.close()
                    self.client = None
                self._connect()

    def _start_retry(self):
        if self._retry_thread and self._retry_thread.is_alive():
            return
        self._retry_stop.clear()
        self._retry_thread = threading.Thread(
            target=self._retry_loop, daemon=True)
        self._retry_thread.start()

    def _disconnect(self):
        self._retry_stop.set()
        if self.client:
            self.client.close()

    def _require(self):
        if not self.enabled:
            raise self.gcode.error(
                "ACE mode is OFF. Run ACE_ON first (Box mode must be off).")
        if not self.client or self.client.dead:
            self._connect()
        if not self.client:
            raise self.gcode.error(
                "ACE Pro not connected yet. Auto-retry is running; "
                "check ACE power/USB.")

    def _assist(self, gcmd, idx, on, required=False):
        """Arm/disarm stock feed assist on one lane (all lanes).

        start_feed_assist/stop_feed_assist {index} only, proven
        shape in ValgACE/ACEPRO/multiACE gen1 drivers. No
        wait-ready: assist is a mode, slot status while
        assisting is not proven ready-shaped. Reply code logged.
        """
        if not self.feed_assist or idx is None or idx < 0:
            return True
        if on and self.assist_slot == idx:
            return True
        if not on and self.assist_slot != idx:
            return True
        if on and self.assist_slot != -1:
            self._assist(gcmd, self.assist_slot, False)
        method = "start_feed_assist" if on else "stop_feed_assist"
        try:
            reply = self.client.call(method, {"index": idx},
                                     timeout=10)
        except Exception as e:
            reply = None
            gcmd.respond_info("ACE %s slot %d error: %s"
                              % (method, idx + 1, e))
        gcmd.respond_info(
            "ACE %s slot %d reply code=%s: %s"
            % (method, idx + 1, (reply or {}).get("code"),
               json.dumps(reply) if reply else "no reply"))
        if _ok(reply):
            self.assist_slot = idx if on else -1
            return True
        if required:
            raise gcmd.error(
                "ACE %s slot %d failed: %s. Feed assist is "
                "required for purge/print; not continuing "
                "unassisted." % (method, idx + 1, reply))
        gcmd.respond_info(
            "WARNING: ACE %s slot %d not confirmed"
            % (method, idx + 1))
        if not on:
            self.assist_slot = -1
        return False

    def _assist_loaded(self, gcmd, required=False):
        if self.loaded_slot != -1:
            return self._assist(gcmd, self.loaded_slot, True,
                                required=required)
        return True

    def cmd_on(self, gcmd):
        self.enabled = True
        self._start_retry()
        if not self.client or self.client.dead:
            self._connect()
        if self.client and not self.client.dead:
            self._assist_loaded(gcmd)
        gcmd.respond_info(
            "ACE mode ON. QIDI Box mode/auto-reload must be OFF.")

    def cmd_off(self, gcmd):
        if self.client and not self.client.dead \
                and self.assist_slot != -1:
            self._assist(gcmd, self.assist_slot, False)
        self.enabled = False
        gcmd.respond_info("ACE mode OFF. Box mode can be used again.")

    def _slot_idx(self, gcmd):
        return gcmd.get_int("SLOT", 1, minval=1, maxval=4) - 1

    def _sleep(self, seconds):
        # Reactor pause, never time.sleep: blocking the Klipper
        # reactor during a long ACE feed starves MCU/heater timers
        # ("MCU shutdown: Timer too close" on the test printer swap test).
        reactor = self.printer.get_reactor()
        reactor.pause(reactor.monotonic() + seconds)

    # ---- remembered per-slot lengths ----
    def _saved_vars(self):
        try:
            obj = self.printer.lookup_object("save_variables")
        except Exception:
            return None
        return getattr(obj, "allVariables", None)

    def _load_saved_lengths(self):
        self._load_saved_state()

    def _load_saved_state(self):
        variables = self._saved_vars()
        if not variables:
            return
        for i in range(4):
            val = variables.get("ace_slot%d_gate_length" % (i + 1))
            try:
                val = int(val)
            except (TypeError, ValueError):
                val = 0
            if val > 0:
                self.gate_lengths[i] = val
            val = variables.get("ace_slot%d_park_feed" % (i + 1))
            try:
                val = int(val)
            except (TypeError, ValueError):
                val = 0
            if val > 0:
                self.park_feed_lengths[i] = val
            state = variables.get("ace_slot%d_state" % (i + 1))
            if state in ("at_gate", "parked", "loaded"):
                self.slot_states[i] = state
        try:
            loaded = int(variables.get("ace_loaded_slot", -1))
        except (TypeError, ValueError):
            loaded = -1
        if 0 <= loaded < 4 and self.slot_states.get(loaded) == "loaded":
            self.loaded_slot = loaded

    def _set_state(self, gcmd, idx, state):
        self.slot_states[idx] = state
        if state == "loaded":
            self.loaded_slot = idx
        elif self.loaded_slot == idx:
            self.loaded_slot = -1
        if self._saved_vars() is not None:
            try:
                # Klipper strips outer double quotes, so nest single
                # quotes: VALUE="'loaded'" reaches SAVE_VARIABLE as
                # the Python literal 'loaded', not bare loaded.
                self.gcode.run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=ace_slot%d_state "
                    "VALUE=\"'%s'\"" % (idx + 1, state))
                self.gcode.run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=ace_loaded_slot VALUE=%d"
                    % self.loaded_slot)
            except Exception as e:
                if gcmd:
                    gcmd.respond_info(
                        "ACE state kept in memory only, save failed: %s"
                        % e)

    def _record_gate_length(self, gcmd, idx, length):
        length = int(round(length))
        if length <= 0:
            return
        self.gate_lengths[idx] = length
        name = "ace_slot%d_gate_length" % (idx + 1)
        if self._saved_vars() is not None:
            try:
                self.gcode.run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=%s VALUE=%d" % (name, length))
                gcmd.respond_info(
                    "ACE slot %d gate length remembered: %d mm (saved)"
                    % (idx + 1, length))
                return
            except Exception as e:
                gcmd.respond_info(
                    "ACE slot %d gate length %d mm kept in memory only, "
                    "save_variables failed: %s" % (idx + 1, length, e))
                return
        gcmd.respond_info(
            "ACE slot %d gate length %d mm kept in memory only; put "
            "slot%d_gate_length: %d in ace.cfg to keep it"
            % (idx + 1, length, idx + 1, length))

    def _record_park_feed(self, gcmd, idx, length):
        # Diagnostic only: parked-load actual. Never gate length.
        length = int(round(length))
        if length <= 0:
            return
        self.park_feed_lengths[idx] = length
        if self._saved_vars() is not None:
            try:
                self.gcode.run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=ace_slot%d_park_feed "
                    "VALUE=%d" % (idx + 1, length))
            except Exception:
                pass
        gcmd.respond_info(
            "ACE slot %d parked load fed %d mm actual "
            "(park_length %d, gate length unchanged %s)"
            % (idx + 1, length, self.park,
               self.gate_lengths.get(idx, "unknown")))

    # ---- hall sensor ----
    def _hall_diameter(self):
        try:
            hall = self.printer.lookup_object(
                "hall_filament_width_sensor")
        except Exception:
            raise self.gcode.error(
                "hall_filament_width_sensor not found. Verify sensor "
                "objects on this printer before ACE load.")
        status = hall.get_status(self.printer.get_reactor().monotonic())
        return float(status.get("Diameter", 0) or 0)

    def _stop_move(self, gcmd, idx, methods):
        for method in methods:
            try:
                reply = self.client.call(method, {"index": idx},
                                         timeout=5)
            except OSError as e:
                gcmd.respond_info("%s: USB error %s" % (method, e))
                continue
            gcmd.respond_info("%s reply: %s"
                              % (method, json.dumps(reply)
                                 if reply else "no reply"))
            if _ok(reply):
                return True
        return False

    def _move(self, gcmd, method, idx, length, speed):
        """Send one feed/unwind chunk, log reply code, raise on fail."""
        params = {"index": idx, "length": int(length),
                  "speed": int(speed)}
        if method == "unwind_filament":
            params["mode"] = 0
        reply = self.client.call(method, params, timeout=20)
        gcmd.respond_info(
            "ACE %s slot %d length=%d speed=%d reply code=%s: %s"
            % (method, idx + 1, int(length), int(speed),
               (reply or {}).get("code"),
               json.dumps(reply) if reply else "no reply"))
        if not _ok(reply):
            raise gcmd.error("ACE %s slot %d failed: %s"
                             % (method, idx + 1, reply))
        return reply

    def _ace_ready(self, reply, idx):
        result = (reply or {}).get("result") or {}
        if result.get("status") == "busy":
            return False
        return _slot_state(reply, idx) in ("ready", "empty")

    def _wait_ready(self, gcmd, idx, timeout_s, label,
                    hall_check=None):
        """Poll ACE/slot until ready; never guess from length/speed.

        Returns True if hall_check() fired while waiting (caller
        stops the move), False when ACE+slot are ready. Raises on
        timeout rather than sending next chunk into a busy ACE.
        """
        polls = max(1, int(timeout_s / self.poll_s))
        for _ in range(polls):
            self._sleep(self.poll_s)
            if hall_check is not None and hall_check():
                return True
            reply = self.client.call("get_status")
            if self._ace_ready(reply, idx):
                gcmd.respond_info(
                    "ACE slot %d ready after %s (status=%s slot=%s)"
                    % (idx + 1, label,
                       ((reply or {}).get("result") or {}).get("status"),
                       _slot_state(reply, idx)))
                return False
        raise gcmd.error(
            "ACE slot %d still busy %.0fs after %s; not sending "
            "next chunk. Check ACE by hand."
            % (idx + 1, timeout_s, label))

    def _feed_until_hall(self, gcmd, idx, length, speed):
        """Feed, poll hall; stop_feed on Diameter>0.5.

        Returns (tripped, estimated_fed_mm). Estimate is poll count x
        interval x speed, refined on every later load. If hall does
        not trip in the calculated time, keep polling hall while
        waiting for ACE/slot ready: actual feed can run longer
        than length/speed, and next chunk must not interrupt it.
        """
        self._move(gcmd, "feed_filament", idx, length, speed)
        polls = int(length / float(speed) / self.poll_s) + 4
        for poll in range(1, polls + 1):
            self._sleep(self.poll_s)
            if self._hall_diameter() > 0.5:
                fed = min(float(length), poll * self.poll_s * speed)
                stopped = self._stop_move(
                    gcmd, idx,
                    ("stop_feed_filament", "stop_unwind_filament"))
                if not stopped:
                    gcmd.respond_info(
                        "WARNING: hall sensor tripped but no stop "
                        "command reported success; feed may run on.")
                self._wait_ready(gcmd, idx, 30.0, "feed stop")
                return True, fed
        hit = self._wait_ready(
            gcmd, idx, 30.0, "feed chunk",
            hall_check=lambda: self._hall_diameter() > 0.5)
        if hit:
            stopped = self._stop_move(
                gcmd, idx,
                ("stop_feed_filament", "stop_unwind_filament"))
            if not stopped:
                gcmd.respond_info(
                    "WARNING: hall sensor tripped but no stop "
                    "command reported success; feed may run on.")
            self._wait_ready(gcmd, idx, 30.0, "feed stop")
            return True, float(length)
        return False, float(length)

    def _unwind_until_hall_clear(self, gcmd, idx, length, speed):
        """Unwind in 100mm chunks until hall clears, then stop.

        Park-only, never full gate pull (the maintainer 2026-12-26, lane4
        kept pulling all the way back): gate length must not
        become one long unwind. Loaded tail is only
        extra_to_extruder past hall, so clear phase caps at
        extra+300mm in 25mm chunks (overshoot <=25mm); if hall
        still sees filament then (other lane/fragment, or slot
        reads empty), stop and error instead of ejecting the
        lane to the gate. Caller then unwinds park_length more:
        tail ends park_length (+overshoot) behind hall, past
        adapter merge. Returns True when hall cleared.
        """
        if self._hall_diameter() <= 0.5:
            return True
        max_clear = min(int(length), self.extra + 300)
        total = 0
        while total < max_clear:
            chunk = min(25, max_clear - total)
            self._move(gcmd, "unwind_filament", idx, chunk, speed)
            cleared = self._wait_ready(
                gcmd, idx, chunk / float(speed) + 30.0,
                "unwind chunk",
                hall_check=lambda: self._hall_diameter() <= 0.5)
            total += chunk
            if cleared:
                self._stop_move(gcmd, idx,
                                ("stop_unwind_filament",
                                 "stop_feed_filament"))
                self._wait_ready(gcmd, idx, 30.0, "unwind stop")
                gcmd.respond_info(
                    "ACE slot %d hall cleared after %d mm unwind; "
                    "parking past adapter merge only"
                    % (idx + 1, total))
                return True
            if _slot_state(self.client.call("get_status"),
                           idx) == "empty":
                gcmd.respond_info(
                    "ACE slot %d reads empty after %d mm unwind "
                    "but hall still sees filament; stopping, "
                    "not pulling farther" % (idx + 1, total))
                return False
        gcmd.respond_info(
            "ACE slot %d hall still sees filament after %d mm "
            "park unwind cap; stopping instead of pulling to gate"
            % (idx + 1, total))
        return False

    def _feed_more_until_hall(self, gcmd, idx, total, max_total):
        """Keep feeding chunks until hall trips or generous max.

        Remembered/park distance is only the fast approach, never
        a cap: tail may be at ACE gate, not just past adapter
        merge (lane4 the test printer 2026-12-26 fed remembered+creep and
        stopped short of hall). Returns (tripped, total_fed).
        """
        while total < max_total:
            chunk = min(500, int(max_total - total))
            gcmd.respond_info(
                "ACE slot %d hall not seen yet after %d mm; "
                "feeding more (%d mm chunk, max %d mm)..."
                % (idx + 1, int(total), chunk, int(max_total)))
            tripped, fed = self._feed_until_hall(
                gcmd, idx, chunk, self.feed_speed)
            total += fed
            if tripped:
                return True, total
            self._sleep(0.5)
        return False, total

    def _wait_move(self, length, speed):
        # Kept for compatibility only. Move completion is
        # _wait_ready (ACE/slot status), never length/speed alone.
        self._sleep(length / float(speed) + 0.5)

    # ---- QIDI stock sequences ----
    def _extruder_temp(self):
        try:
            ext = self.printer.lookup_object("extruder")
            status = ext.get_status(
                self.printer.get_reactor().monotonic())
            return float(status.get("temperature", 0) or 0), \
                bool(status.get("can_extrude"))
        except Exception:
            return 0.0, False

    def _printing(self):
        try:
            stats = self.printer.lookup_object("print_stats")
            status = stats.get_status(
                self.printer.get_reactor().monotonic())
            return status.get("state") in ("printing", "paused")
        except Exception:
            return False

    def _run_gcode(self, script):
        self.gcode.run_script_from_command(script)

    def _in_slicer_block(self):
        return self._toolchange_active \
            or self._cut_done_slot is not None

    def _sensors_off(self, gcmd):
        # Before ACE movement outside slicer change block: hall
        # tail passing during unload is intentional, not runout.
        if self._in_slicer_block():
            return False
        self._run_gcode("DISABLE_ALL_SENSOR")
        self._sensors_disabled = True
        gcmd.respond_info(
            "ACE sensors disabled for filament movement")
        return True

    def _sensors_on(self, gcmd):
        # Only after successful load/change with filament at hall.
        # Unload/eject/error never call this: sensors stay disabled
        # rather than enabling an empty path.
        if self._in_slicer_block() or not self._sensors_disabled:
            return False
        self._run_gcode("ENABLE_ALL_SENSOR")
        self._sensors_disabled = False
        gcmd.respond_info("ACE sensors re-enabled, filament loaded")
        return True

    def _stock_temp(self, gcmd):
        temp = gcmd.get_int("TEMP", 0, minval=0, maxval=350)
        if temp:
            return temp
        try:
            ext = self.printer.lookup_object("extruder")
            status = ext.get_status(
                self.printer.get_reactor().monotonic())
            target = int(float(status.get("target", 0) or 0))
            if target >= 180:
                return target
        except Exception:
            pass
        return self.stock_temp

    def _wipe_lines(self, temp):
        # Stock M603/M604 wipe moves, minus M106 S255 +
        # M104 S<temp-100> cool-down: target stays at temp.
        return [
            "G1 Y318 F9000",
            "G1 Y322 F600",
            "G1 Y318 F9000",
            "G1 Y322 F600",
            "G1 Y308 F30000",
            "G1 Y324 F600",
            "M106 S0",
            "M104 S%d" % temp,
            "M400",
        ]

    def _toolhead_status(self):
        try:
            toolhead = self.printer.lookup_object("toolhead")
            return toolhead.get_status(
                self.printer.get_reactor().monotonic())
        except Exception:
            return {}

    def _require_homed(self):
        homed = str(self._toolhead_status().get("homed_axes", ""))
        if not all(axis in homed for axis in "xyz"):
            raise self.gcode.error(
                "ACE cut/trash needs XYZ homed first. ACE script "
                "will not home or bed-level; home the printer, "
                "then retry.")

    def _z_lift_lines(self):
        if self._printing():
            return []
        status = self._toolhead_status()
        pos = status.get("position") or [0, 0, 0]
        z = float(pos[2]) if len(pos) > 2 else 0.0
        axis_max = status.get("axis_maximum") or [0, 0, 0]
        z_max = float(axis_max[2]) if len(axis_max) > 2 else 0.0
        target = 35.0  # lift only to clear height, never cumulative
        if z_max > 0:
            target = min(target, z_max)
        if target <= z:
            return []
        return ["G1 Z%.2f F900" % target]

    def _accel_restore_line(self):
        accel = self._toolhead_status().get("max_accel")
        try:
            accel = int(float(accel))
        except (TypeError, ValueError):
            accel = 10000
        return "M204 S%d" % accel

    def _direct_cut_lines(self):
        # Exact stock M603 cutter positions, minus _CG28 homing.
        return self._z_lift_lines() + [
            "G90",
            "M204 S10000",
            "G1 Y150 F9000",
            "G1 X305 F9000",
            "G1 Y20 F9000",
            "G1 Y5 F3000",
            "G4 P500",
            "G1 Y20 F9000",
            "G1 Y5 F3000",
            "G4 P500",
            "G1 Y20 F9000",
            "M400",
        ]

    def _direct_trash_lines(self, load=False):
        # Exact stock trash positions, minus _CG28 homing.
        # Unload: M603 X56/Y310/Y324/X95. Load: M604 X95/Y312/
        # Y316/Y320/Y324 (step back first if already at trash).
        if load:
            pos = self._toolhead_status().get("position") or [0, 0, 0]
            y = float(pos[1]) if len(pos) > 1 else 0.0
            lines = self._z_lift_lines() + ["G90", "M204 S10000"]
            if y > 300:
                lines += ["G91", "G1 Y-20 F9000", "G90"]
            return lines + [
                "G1 X95 F12000",
                "G1 Y312 F12000",
                "G1 Y316 F600",
                "G1 Y320 F9000",
                "G1 Y324 F600",
                "M400",
            ]
        return [
            "G90",
            "G1 X56 F12000",
            "G1 Y310 F12000",
            "G1 Y324 F600",
            "G1 X95 F600",
            "M400",
        ]

    def _run_stock_unload(self, gcmd):
        """Direct cut/trash/purge, extruder heat stays on."""
        self._require_homed()
        temp = self._stock_temp(gcmd)
        lines = ["M104 S%d" % temp, "M83"]
        _temp_now, can_extrude = self._extruder_temp()
        if can_extrude:
            lines += ["M83", "G1 E-5 F1800"]  # stay M83: slicer prints relative; M82 here broke flush/tan E (Cube 2026-12-26)
        lines += self._direct_cut_lines()
        lines += self._direct_trash_lines(load=False)
        lines += [
            "M109 S%d" % temp,
            "M106 S0",
            "G92 E0",
            "G1 E5 F50",
            "G1 E%d F200" % max(0, self.unload_purge_length - 5),
            "G92 E0",
            "G1 E-0.8 F200",
            "G4 P300",
        ] + self._wipe_lines(temp) + [self._accel_restore_line()]
        gcmd.respond_info(
            "ACE direct cut/trash/purge at %dC, heat stays on, "
            "no homing..." % temp)
        self._run_gcode("\n".join(lines))

    def _run_stock_load(self, gcmd):
        """Direct trash/purge new filament, heat stays on."""
        self._require_homed()
        temp = self._stock_temp(gcmd)
        lines = ["M104 S%d" % temp, "M83"]
        lines += self._direct_trash_lines(load=True)
        lines += [
            "M109 S%d" % temp,
            "M106 S0",
            "G92 E0",
            "G1 E5 F50",
            "G92 E0",
            "G1 E%d F300" % max(0, self.purge_length - 5),
            "G92 E0",
            "G1 E-0.8 F200",
            "G4 P300",
        ] + self._wipe_lines(temp) + [self._accel_restore_line()]
        gcmd.respond_info(
            "ACE direct trash/purge at %dC, heat stays on, "
            "no homing..." % temp)
        self._run_gcode("\n".join(lines))

    def _run_stock(self, gcmd, label):
        if label == "unload":
            self._run_stock_unload(gcmd)
        else:
            self._run_stock_load(gcmd)

    def cmd_purge(self, gcmd):
        self._require()
        self._assist_loaded(gcmd, required=True)
        self._run_stock_load(gcmd)

    # ---- load / unload / eject ----
    def _unwind_to_park(self, gcmd, idx, stock=True):
        """Old tail back only past adapter merge, not ACE gate.

        Parked = park_length behind hall, past the merge, so the
        other lane can feed through the shared path. Standalone
        loaded: direct cut/trash/purge first, heat stays on.
        Slicer toolchange: cut already done, ACE only unwinds.
        """
        self._assist(gcmd, idx, False)
        if self.slot_states.get(idx) == "at_gate":
            return
        if self.slot_states.get(idx) == "parked" \
                and self._hall_diameter() <= 0.5:
            return
        # Parked but hall sees filament (tail sticking into
        # shared path): re-park, no cut. Loaded: cut first.
        if stock and self.slot_states.get(idx) == "loaded":
            self._run_stock(gcmd, "unload")
        length = self.extra + 300
        gcmd.respond_info(
            "ACE slot %d %s: unwinding past adapter merge..."
            % (idx + 1, self.slot_states.get(idx)))
        if not self._unwind_until_hall_clear(
                gcmd, idx, length, self.feed_speed):
            raise gcmd.error(
                "ACE slot %d unwind-to-park check failed: hall "
                "still sees filament." % (idx + 1))
        if self.park:
            self._move(gcmd, "unwind_filament", idx, self.park,
                       self.feed_speed)
            self._wait_ready(
                gcmd, idx,
                self.park / float(self.feed_speed) + 30.0,
                "park unwind")
        self._set_state(gcmd, idx, "parked")
        self.park_feed_lengths.pop(idx, None)
        gcmd.respond_info(
            "ACE slot %d parked %d mm behind hall, past adapter "
            "merge (gate length %s unchanged)"
            % (idx + 1, self.park,
               self.gate_lengths.get(idx, "unknown")))

    # Old name kept for internal callers/tests.
    _unwind_to_gate = _unwind_to_park

    def _clear_other_slots(self, gcmd, idx, stock=True):
        for other in range(4):
            if other != idx and self.slot_states.get(other) == "loaded":
                self._unwind_to_park(gcmd, other, stock=stock)


    def _extra_feed_to_gears(self, gcmd, idx):
        """ACE extra feed hall->gears + slow extruder E pull.

        ACE move sent first, E pull queued (no M400) so gears turn
        while ACE feeds and while _wait_ready reactor-pauses.
        Cold extruder: no E pull (min extrude temp would error);
        ACE feed only, seating proven by later hot purge.
        """
        if not self.extra:
            return
        gcmd.respond_info(
            "ACE slot %d at hall: feeding extra %d mm to "
            "extruder gears..." % (idx + 1, self.extra))
        self._move(gcmd, "feed_filament", idx, self.extra,
                   self.creep_speed)
        _temp_now, can_extrude = self._extruder_temp()
        if self.extra_pull and can_extrude:
            gcmd.respond_info(
                "ACE slot %d extruder slow pull E%d F%d while "
                "ACE extra-feeds, gears grab tip"
                % (idx + 1, self.extra_pull,
                   self.extra_pull_feedrate))
            self._run_gcode(
                "M83\nG1 E%d F%d"  # stay M83 relative, never M82
                % (self.extra_pull, self.extra_pull_feedrate))
        elif self.extra_pull:
            gcmd.respond_info(
                "ACE slot %d extruder cold, no E pull during "
                "extra feed; hot purge must prove seating"
                % (idx + 1))
        self._wait_ready(
            gcmd, idx,
            self.extra / float(self.creep_speed) + 30.0,
            "extra feed to gears")

    def cmd_change(self, gcmd, idx=None, stock_override=None):
        self._require()
        if idx is None:
            idx = self._slot_idx(gcmd)
        if self.slot_states.get(idx) == "loaded" \
                and self.loaded_slot == idx:
            if self._print_purge_pending == idx:
                # Loaded before PRINT_START while unhomed; now
                # homed/hot, purge to clear colors before printing.
                self._sensors_off(gcmd)
                self._assist(gcmd, idx, True, required=True)
                self._run_stock(gcmd, "load")
                self._print_purge_pending = None
                self._sensors_on(gcmd)
                gcmd.respond_info(
                    "ACE slot %d initial purge done" % (idx + 1))
                return
            self._assist(gcmd, idx, True, required=True)
            gcmd.respond_info("ACE slot %d already loaded" % (idx + 1))
            return
        self.cmd_load(gcmd, idx=idx, stock_override=stock_override)

    def cmd_set_state(self, gcmd):
        idx = self._slot_idx(gcmd)
        state = gcmd.get("STATE", "at_gate").strip().lower()
        if state not in ("at_gate", "parked", "loaded"):
            raise gcmd.error("STATE must be at_gate, parked or loaded")
        self._set_state(gcmd, idx, state)
        gcmd.respond_info("ACE slot %d state set to %s (no movement)"
                          % (idx + 1, state))

    def cmd_recalibrate(self, gcmd):
        """Clear remembered length(s); next Load calibrates again.

        Safe only at gate: refuses loaded/parked slots and any slot
        while hall sees filament. SLOT=0 means all four lanes.
        """
        slot = gcmd.get_int("SLOT", 0, minval=0, maxval=4)
        idxs = list(range(4)) if slot == 0 else [slot - 1]
        if self._hall_diameter() > 0.5:
            raise gcmd.error(
                "Recalibrate refused: hall sensor sees filament. "
                "Unload/eject first; nothing cleared.")
        for idx in idxs:
            if self.slot_states.get(idx) in ("parked", "loaded"):
                raise gcmd.error(
                    "Recalibrate refused: slot %d is %s, not at gate. "
                    "Eject or change slot first; nothing cleared."
                    % (idx + 1, self.slot_states.get(idx)))
        for idx in idxs:
            self.gate_lengths.pop(idx, None)
            self.park_feed_lengths.pop(idx, None)
            self._set_state(gcmd, idx, "at_gate")
            if self._saved_vars() is not None:
                try:
                    self.gcode.run_script_from_command(
                        "SAVE_VARIABLE VARIABLE=ace_slot%d_gate_length VALUE=0"
                        % (idx + 1))
                except Exception as e:
                    gcmd.respond_info(
                        "Slot %d length cleared in memory only, save "
                        "failed: %s" % (idx + 1, e))
            gcmd.respond_info(
                "ACE slot %d recalibrate: gate length cleared. "
                "Next Load calibrates automatically to hall sensor."
                % (idx + 1))

    def cmd_load(self, gcmd, idx=None, stock_override=None):
        self._require()
        if idx is None:
            idx = self._slot_idx(gcmd)
        state = _slot_state(self.client.call("get_status"), idx)
        if not state or state == "empty":
            self._set_state(gcmd, idx, "at_gate")
            raise gcmd.error("ACE slot %d empty. Nothing fed."
                             % (idx + 1))
        if self.slot_states.get(idx) == "loaded" \
                and self._hall_diameter() > 0.5:
            self._assist(gcmd, idx, True, required=True)
            gcmd.respond_info("ACE slot %d already loaded" % (idx + 1))
            return
        in_slicer_block = self._in_slicer_block()
        self._sensors_off(gcmd)
        # Never feed a new slot while old tail is in shared path.
        if stock_override is not None:
            stock = stock_override
        else:
            stock = gcmd.get_int("STOCK", 1, minval=0, maxval=1)
        if stock_override is None and not stock \
                and not self._toolchange_active \
                and self._cut_done_slot is None:
            # Initial T at print start / manual T: no slicer cut
            # block preceded it, old lane may be uncut in gears.
            # Full direct cut/trash/purge change, heat stays on.
            stock = 1
            gcmd.respond_info(
                "ACE initial toolchange: no slicer cut block, "
                "doing full cut/trash/purge change")
        self._clear_other_slots(gcmd, idx, stock=bool(stock))
        if self._hall_diameter() > 0.5:
            raise gcmd.error(
                "Hall sensor already sees filament (Diameter > 0.5). "
                "Unload first; nothing fed.")
        fixed = gcmd.get_int("LENGTH", 0, minval=0, maxval=5000)
        if self.slot_states.get(idx) == "parked" and not fixed:
            # Parked past adapter merge: fast to near hall, creep in.
            gcmd.respond_info(
                "ACE slot %d parked past adapter merge: feeding "
                "to sensor..." % (idx + 1))
            tripped = False
            total = 0.0
            fast = max(0, self.park - self.margin)
            if fast:
                tripped, fed = self._feed_until_hall(
                    gcmd, idx, fast, self.feed_speed)
                total += fed
            if not tripped:
                creep = self.margin + 200
                tripped, fed = self._feed_until_hall(
                    gcmd, idx, creep, self.creep_speed)
                total += fed
            if not tripped:
                # Tail farther back than park point (e.g. gate):
                # park distance is not a cap, feed until hall.
                max_total = min(5000, max(self.cal_length,
                                          self.park + 2000))
                tripped, total = self._feed_more_until_hall(
                    gcmd, idx, total, max_total)
            if not tripped:
                raise gcmd.error(
                    "ACE parked load slot %d: hall never saw "
                    "filament after %d mm. State left parked; "
                    "check path." % (idx + 1, int(total)))
            self._record_park_feed(gcmd, idx, total)
        elif fixed:
            tripped, fed = self._feed_until_hall(
                gcmd, idx, fixed, self.feed_speed)
            total = fed
        elif idx in self.gate_lengths:
            remembered = self.gate_lengths[idx]
            fast = max(0, remembered - self.margin)
            total = 0.0
            tripped = False
            if fast:
                tripped, fed = self._feed_until_hall(
                    gcmd, idx, fast, self.feed_speed)
                total += fed
                if not tripped:
                    self._sleep(0.5)
            if not tripped:
                creep = self.margin + 200
                tripped, fed = self._feed_until_hall(
                    gcmd, idx, creep, self.creep_speed)
                total += fed
            if not tripped:
                # Remembered length is not a cap: tail may have
                # been pulled all the way back to gate/adapter,
                # farther than remembered pullback distance.
                # Keep feeding until hall trips, generous max.
                max_total = min(5000, max(self.cal_length,
                                          remembered + 2000))
                tripped, total = self._feed_more_until_hall(
                    gcmd, idx, total, max_total)
            if not tripped:
                raise gcmd.error(
                    "ACE load slot %d: hall sensor never saw filament "
                    "after %d mm (remembered was %d mm). Check path."
                    % (idx + 1, int(total), remembered))
            # At_gate start only: update gate length from actual.
            # Short trip guard: tail near hall must not overwrite
            # full gate length (lane4 1275 -> 200, 2026-12-26).
            if total >= remembered * 0.5:
                self._record_gate_length(gcmd, idx, total)
            else:
                gcmd.respond_info(
                    "ACE slot %d hall tripped after only %d mm; "
                    "keeping gate length %d mm (tail was not at gate)"
                    % (idx + 1, int(total), remembered))
        else:
            gcmd.respond_info(
                "ACE slot %d first load: calibrating, feeding to "
                "hall sensor..." % (idx + 1))
            tripped, total = self._feed_until_hall(
                gcmd, idx, self.cal_length, self.feed_speed)
            if not tripped:
                raise gcmd.error(
                    "ACE load slot %d: hall sensor never saw filament "
                    "in %d mm calibration feed. Check path."
                    % (idx + 1, self.cal_length))
            self._record_gate_length(gcmd, idx, total)
        self._extra_feed_to_gears(gcmd, idx)
        self._set_state(gcmd, idx, "loaded")
        # Assist BEFORE purge, stays armed for print (all lanes).
        self._assist(gcmd, idx, True, required=True)
        if stock or in_slicer_block:
            # ACE load done; direct trash/purge, heat on.
            # Slicer-block T: our own 125mm purge too, before
            # slicer flush, so new color is proven moving and
            # old color cleared (the maintainer: feed enough on purge).
            if in_slicer_block and not stock:
                gcmd.respond_info(
                    "ACE slot %d slicer-block load: own %d mm "
                    "purge before slicer flush"
                    % (idx + 1, self.purge_length))
            self._run_stock(gcmd, "load")
        if self._hall_diameter() <= 0.5:
            raise gcmd.error(
                "ACE load slot %d check failed: hall Diameter <= 0.5, "
                "filament not seen at toolhead." % (idx + 1))
        if self._print_purge_pending is not None \
                and self._print_purge_pending != idx:
            self._print_purge_pending = None
        self._sensors_on(gcmd)
        gcmd.respond_info("ACE slot %d loaded, hall sensor confirms"
                          % (idx + 1))

    # ---- slicer Box command mapping ----
    def cmd_tool_change_start(self, gcmd):
        self._toolchange_active = True
        self._cut_done_slot = None
        gcmd.respond_info("ACE toolchange block start")

    def cmd_tool_change_end(self, gcmd):
        self._toolchange_active = False
        self._cut_done_slot = None
        # Slicer ENABLE_ALL_SENSOR follows TOOL_CHANGE_END.
        self._sensors_disabled = False
        if self.enabled and self.client:
            self._assist_loaded(gcmd, required=True)
        gcmd.respond_info("ACE toolchange block end")

    def cmd_print_tool(self, gcmd):
        # ACTIVATE_SPOOL_FOR_TOOL T=n runs before PRINT_START.
        # Stock Box loads initial lane in PRINT_START; Box off
        # skips it, then PRINT_START ENABLE_ALL_SENSOR with empty
        # hall runout-pauses before initial T. Load lane here.
        self._toolchange_active = False
        self._cut_done_slot = None
        if not self.enabled:
            gcmd.respond_info(
                "ACE mode OFF: initial tool load left to printer")
            return
        tool = gcmd.get_int("T", -1, minval=-1, maxval=3)
        if tool < 0:
            gcmd.respond_info("ACE print tool: no T given, no load")
            return
        idx = tool
        if self.slot_states.get(idx) == "loaded" \
                and self.loaded_slot == idx \
                and self._hall_diameter() > 0.5:
            self._assist(gcmd, idx, True, required=True)
            gcmd.respond_info(
                "ACE slot %d already loaded for print start"
                % (idx + 1))
            return
        homed = str(self._toolhead_status().get("homed_axes", ""))
        if not all(axis in homed for axis in "xyz"):
            other_loaded = [i for i in range(4)
                            if i != idx
                            and self.slot_states.get(i) == "loaded"]
            if other_loaded:
                # Hall sees old filament at PRINT_START enable, so
                # no runout; initial T full change (sensor guard)
                # after homing/heating does cut/swap/purge.
                gcmd.respond_info(
                    "ACE slot %d loaded, unhomed: swap to slot %d "
                    "deferred to initial T after PRINT_START"
                    % (other_loaded[0] + 1, idx + 1))
                return
            # ACE load only now; trash/purge needs homed XYZ, so
            # purge pending until initial T. Sensors off during
            # feed, on after: PRINT_START enable sees filament.
            gcmd.respond_info(
                "ACE initial load slot %d before PRINT_START "
                "(unhomed, purge at initial T)" % (idx + 1))
            self.cmd_load(gcmd, idx=idx, stock_override=0)
            self._print_purge_pending = idx
            return
        gcmd.respond_info(
            "ACE initial load slot %d before PRINT_START, full "
            "cut/trash/purge change, heat stays on" % (idx + 1))
        self._print_purge_pending = None
        self.cmd_change(gcmd, idx=idx)

    def cmd_cut(self, gcmd):
        # CUT_FILAMENT T=n: direct cutter only. Slicer already
        # retracted E-5 and calls MOVE_TO_TRASH next; no trash,
        # no purge here (no double).
        self._require()
        idx = self._slot_idx(gcmd)
        self._require_homed()
        self._assist(gcmd, idx, False)
        self._sensors_off(gcmd)
        temp = self._stock_temp(gcmd)
        lines = ["M104 S%d" % temp] + self._direct_cut_lines() \
            + [self._accel_restore_line(), "M104 S%d" % temp, "M400"]
        gcmd.respond_info(
            "ACE direct cut slot %d at %dC, heat stays on"
            % (idx + 1, temp))
        self._run_gcode("\n".join(lines))
        self._toolchange_active = True
        self._cut_done_slot = idx

    def cmd_trash(self, gcmd):
        if not self.enabled:
            self._run_gcode("MOVE_TO_TRASH")
            return
        self._require_homed()
        lines = self._direct_trash_lines(load=False) \
            + [self._accel_restore_line()]
        self._run_gcode("\n".join(lines))

    def cmd_clear_flush(self, gcmd):
        # CLEAR_FLUSH/CLEAR_OOZE: slicer already flushed; direct
        # wipe at trash only, no extra purge, heat stays on.
        if not self.enabled:
            return
        temp = self._stock_temp(gcmd)
        self._run_gcode("\n".join(self._wipe_lines(temp)))

    def cmd_unload_gate(self, gcmd):
        # UNLOAD_Tn: ACE unwind old lane past adapter merge. Cut done
        # by CUT_FILAMENT in the change block; if not, cut first.
        self._require()
        idx = self._slot_idx(gcmd)
        if self.slot_states.get(idx) != "at_gate":
            self._sensors_off(gcmd)
        self._toolchange_active = True
        if self.slot_states.get(idx) == "at_gate" or (
                self.slot_states.get(idx) == "parked"
                and self._hall_diameter() <= 0.5):
            gcmd.respond_info(
                "ACE slot %d already clear of merge" % (idx + 1))
            return
        if self.slot_states.get(idx) == "loaded" \
                and self._cut_done_slot != idx:
            self._run_stock(gcmd, "unload")
        self._unwind_to_park(gcmd, idx, stock=False)

    def cmd_feed(self, gcmd):
        """Feed a loaded slot past hall into extruder, fixed length."""
        self._require()
        idx = self._slot_idx(gcmd)
        length = gcmd.get_int("LENGTH", 25, minval=1, maxval=500)
        state = _slot_state(self.client.call("get_status"), idx)
        if not state or state == "empty":
            raise gcmd.error("ACE slot %d empty. Nothing fed."
                             % (idx + 1))
        self._assist(gcmd, idx, False)
        self._sensors_off(gcmd)
        gcmd.respond_info(
            "ACE slot %d feeding %d mm past hall at %d mm/s..."
            % (idx + 1, length, self.creep_speed))
        self._move(gcmd, "feed_filament", idx, length,
                   self.creep_speed)
        self._wait_ready(
            gcmd, idx, length / float(self.creep_speed) + 30.0,
            "feed past hall")
        if self.loaded_slot == idx \
                and self._hall_diameter() > 0.5:
            self._assist(gcmd, idx, True, required=True)
            self._sensors_on(gcmd)
        gcmd.respond_info(
            "ACE slot %d fed %d mm past hall" % (idx + 1, length))

    def cmd_retract(self, gcmd):
        """Fixed pull-back (e.g. parked tail still hitting hall).

        the maintainer 2026-12-26: lane3 parked at 475 still hit hall, pull
        park_length 1000 per the maintainer. Sensors off,
        wait ACE ready, state parked. No cut/trash/heat change.
        """
        self._require()
        idx = self._slot_idx(gcmd)
        length = gcmd.get_int("LENGTH", 100, minval=1, maxval=1000)
        state = _slot_state(self.client.call("get_status"), idx)
        if not state or state == "empty":
            raise gcmd.error("ACE slot %d empty. Nothing retracted."
                             % (idx + 1))
        self._assist(gcmd, idx, False)
        self._sensors_off(gcmd)
        gcmd.respond_info(
            "ACE slot %d retracting %d mm..." % (idx + 1, length))
        self._move(gcmd, "unwind_filament", idx, length,
                   self.feed_speed)
        self._wait_ready(
            gcmd, idx, length / float(self.feed_speed) + 30.0,
            "retract")
        if self.loaded_slot == idx:
            self.loaded_slot = -1
        self.park_feed_lengths.pop(idx, None)
        self._set_state(gcmd, idx, "parked")
        gcmd.respond_info(
            "ACE slot %d retracted %d mm, parked; hall Diameter %.2f"
            % (idx + 1, length, self._hall_diameter()))

    def cmd_unload(self, gcmd):
        """Unload parks tail past adapter merge (not ACE gate)."""
        self._require()
        idx = self._slot_idx(gcmd)
        self._assist(gcmd, idx, False)
        if self.slot_states.get(idx) == "parked" \
                and self._hall_diameter() <= 0.5:
            gcmd.respond_info(
                "ACE slot %d already parked behind hall" % (idx + 1))
            return
        if self.slot_states.get(idx) == "at_gate" \
                and self._hall_diameter() <= 0.5:
            gcmd.respond_info("ACE slot %d already at gate" % (idx + 1))
            return
        self._sensors_off(gcmd)
        stock = gcmd.get_int("STOCK", 1, minval=0, maxval=1)
        if stock and self.slot_states.get(idx) == "loaded":
            # Direct cut/trash/purge first (heat stays on);
            # then ACE script only retracts/unwinds and parks.
            self._run_stock(gcmd, "unload")
        fixed = gcmd.get_int("LENGTH", 0, minval=0, maxval=5000)
        length = fixed or (self.extra + 300)
        if not self._unwind_until_hall_clear(
                gcmd, idx, length, self.feed_speed):
            raise gcmd.error(
                "ACE unload slot %d: hall still sees filament."
                % (idx + 1))
        if self.park:
            self._move(gcmd, "unwind_filament", idx, self.park,
                       self.feed_speed)
            self._wait_ready(
                gcmd, idx,
                self.park / float(self.feed_speed) + 30.0,
                "park unwind")
        self.park_feed_lengths.pop(idx, None)
        self._set_state(gcmd, idx, "parked")
        gcmd.respond_info(
            "ACE slot %d unloaded, parked %d mm behind hall past "
            "adapter merge" % (idx + 1, self.park))

    def cmd_eject(self, gcmd):
        self._require()
        idx = self._slot_idx(gcmd)
        state = _slot_state(self.client.call("get_status"), idx)
        if not state or state == "empty":
            self._set_state(gcmd, idx, "at_gate")
            raise gcmd.error("ACE slot %d already empty." % (idx + 1))
        self._assist(gcmd, idx, False)
        self._sensors_off(gcmd)
        self._move(gcmd, "unwind_filament", idx, self.eject_length,
                   self.eject_speed)
        empty = False
        polls = int(self.eject_length / float(self.eject_speed)
                    / self.poll_s) + 4
        for _ in range(polls):
            self._sleep(self.poll_s)
            if _slot_state(self.client.call("get_status"),
                           idx) == "empty":
                empty = True
                break
        if not empty:
            raise gcmd.error(
                "ACE eject slot %d still not empty after %d mm. "
                "Check by hand." % (idx + 1, self.eject_length))
        stopped = self._stop_move(gcmd, idx, ("stop_unwind_filament",
                                              "stop_feed_filament"))
        self._wait_ready(gcmd, idx, 30.0, "eject stop")
        # No extra pull: the maintainer tested, it only rolled the spool more.
        if _slot_state(self.client.call("get_status"), idx) != "empty":
            raise gcmd.error("ACE eject slot %d does not read empty."
                             % (idx + 1))
        # Gate length is path length, unchanged by eject/reinsert;
        # keep it. Park feed no longer describes tail position.
        self.park_feed_lengths.pop(idx, None)
        self._set_state(gcmd, idx, "at_gate")
        if not stopped:
            raise gcmd.error(
                "ACE slot %d reads empty but stop was never confirmed; "
                "eject NOT claimed clean." % (idx + 1))
        gcmd.respond_info("ACE slot %d ejected, verified empty"
                          % (idx + 1))

    # ---- RFID / manual color-type ----
    def cmd_rfid_rescan(self, gcmd):
        self._require()
        idx = self._slot_idx(gcmd)
        reply = self.client.call("get_status")
        gcmd.respond_info("Before: " + _describe(reply, idx))
        state = _slot_state(reply, idx)
        if not state or state == "empty":
            raise gcmd.error("ACE slot %d empty, nothing rotated."
                             % (idx + 1))
        if detected_by_ace(_slot(reply, idx)):
            gcmd.respond_info(
                "ACE slot %d already detected by RFID. Nothing moved."
                % (idx + 1))
            return
        self._assist(gcmd, idx, False)
        self._sensors_off(gcmd)
        for round_no in range(1, RFID_ROTATE_ROUNDS + 1):
            for method, params in (
                    ("feed_filament",
                     {"index": idx, "length": RFID_ROTATE_MM,
                      "speed": RFID_ROTATE_SPEED}),
                    ("unwind_filament",
                     {"index": idx, "length": RFID_ROTATE_MM,
                      "speed": RFID_ROTATE_SPEED, "mode": 0})):
                self._move(gcmd, method, idx, params["length"],
                           params["speed"])
                polls = int(RFID_ROTATE_MM / float(RFID_ROTATE_SPEED)
                            / self.poll_s) + 2
                for _ in range(polls):
                    self._sleep(self.poll_s)
                    reply = self.client.call("get_status")
                    if _slot_state(reply, idx) == "empty":
                        raise gcmd.error(
                            "ACE slot %d reads empty, rescan stopped."
                            % (idx + 1))
                    if detected_by_ace(_slot(reply, idx)):
                        # Finish unwind back if read during feed.
                        if method == "feed_filament":
                            self._stop_move(
                                gcmd, idx,
                                ("stop_feed_filament",
                                 "stop_unwind_filament"))
                            self._wait_ready(gcmd, idx, 30.0,
                                             "rescan feed stop")
                            self._move(gcmd, "unwind_filament", idx,
                                       RFID_ROTATE_MM,
                                       RFID_ROTATE_SPEED)
                            self._wait_ready(
                                gcmd, idx,
                                RFID_ROTATE_MM
                                / float(RFID_ROTATE_SPEED) + 30.0,
                                "rescan unwind back")
                        if self.loaded_slot != -1 \
                                and self._hall_diameter() > 0.5:
                            self._sensors_on(gcmd)
                        gcmd.respond_info(
                            "RFID rescan PASS: "
                            + _describe(self.client.call("get_status"),
                                        idx))
                        return
                # Wait ACE/slot ready before next rotate chunk.
                self._wait_ready(gcmd, idx, 30.0, "rescan rotate")
            gcmd.respond_info("RFID round %d done, tag not read yet."
                              % round_no)
        raise gcmd.error(
            "RFID tag still not read after %d rotation rounds: %s"
            % (RFID_ROTATE_ROUNDS,
               _describe(self.client.call("get_status"), idx)))

    def cmd_set_slot(self, gcmd):
        """Manual pick sends at once (no save step). Detected slots
        are left alone unless FORCE=1."""
        self._require()
        idx = self._slot_idx(gcmd)
        ftype = gcmd.get("TYPE", "PLA").strip().upper()
        color = gcmd.get("COLOR", "000000").strip().lstrip("#")
        force = gcmd.get_int("FORCE", 0, minval=0, maxval=1)
        if len(color) != 6:
            raise gcmd.error("COLOR must be 6 hex digits, e.g. 00FF00")
        try:
            rgb = [int(color[i:i+2], 16) for i in (0, 2, 4)]
        except ValueError:
            raise gcmd.error("COLOR must be 6 hex digits, e.g. 00FF00")
        reply = self.client.call("get_status")
        gcmd.respond_info("Before: " + _describe(reply, idx))
        if detected_by_ace(_slot(reply, idx)) and not force:
            gcmd.respond_info(
                "ACE slot %d detected by RFID, manual set skipped. "
                "FORCE=1 to override." % (idx + 1))
            return
        for name, params in setter_forms(idx, ftype, rgb):
            gcmd.respond_info("Trying %s: set_filament_info %s"
                              % (name, json.dumps(params)))
            reply = self.client.call("set_filament_info", params,
                                     timeout=10)
            gcmd.respond_info("%s reply: %s"
                              % (name, json.dumps(reply)
                                 if reply else "no reply"))
            if not _ok(reply):
                continue
            for _ in range(3):
                self._sleep(1.0)
                reply = self.client.call("get_status")
                s = _slot(reply, idx)
                gcmd.respond_info("  readback: "
                                  + _describe(reply, idx))
                if (s.get("type") or "").upper() == ftype \
                        and _rgb(s) == rgb:
                    gcmd.respond_info(
                        "PASS with %s: slot %d is %s %s"
                        % (name, idx + 1, ftype, _rgb_hex(rgb)))
                    return
            gcmd.respond_info(
                "%s said success but readback did not stick." % name)
        raise gcmd.error(
            "No setter form stuck for slot %d (%s %s). Forms tried: %s"
            % (idx + 1, ftype, _rgb_hex(rgb),
               ", ".join(n for n, _ in setter_forms(idx, ftype, rgb))))

    # ---- dryer / status ----
    def cmd_dryer_start(self, gcmd):
        self._require()
        temp = gcmd.get_int("TEMP", 45, minval=20, maxval=MAX_TEMP_C)
        minutes = gcmd.get_int("MINUTES", 60, minval=1, maxval=1440)
        reply = self.client.call(
            "drying", {"temp": temp, "fan_speed": FAN_SPEED,
                       "duration": minutes})
        if not _ok(reply):
            raise gcmd.error("ACE dryer start failed: %s" % reply)
        gcmd.respond_info("ACE dryer %dC for %d min" % (temp, minutes))

    def cmd_dryer_stop(self, gcmd):
        if not self.client:
            raise gcmd.error("ACE Pro not connected.")
        for _ in range(3):
            self.client.call("drying_stop")  # NO params field
            for _ in range(10):
                self._sleep(1)
                st = ((self.client.call("get_status") or {})
                      .get("result") or {})
                dryer = st.get("dryer_status") or {}
                if dryer.get("status") == "stop" \
                        and dryer.get("target_temp", 0) == 0:
                    gcmd.respond_info("ACE dryer stopped (verified)")
                    return
        raise gcmd.error(
            "ACE dryer stop NOT verified. Power off ACE if heating.")

    def cmd_status(self, gcmd):
        gcmd.respond_info(
            "ACE enabled=%s loaded_slot=%s feed_assist_slot=%s "
            "slot_states=%s "
            "gate_lengths=%s park_length=%s park_feed=%s status=%s"
            % (self.enabled, self.loaded_slot, self.assist_slot,
               self.slot_states,
               self.gate_lengths, self.park,
               self.park_feed_lengths,
               json.dumps(self.client.latest_status
                          if self.client else None)))

    def get_status(self, eventtime):
        result = {}
        if self.client and self.client.latest_status:
            result = self.client.latest_status.get("result") or {}
        slots = []
        for s in result.get("slots") or []:
            entry = dict(s)
            entry["detected"] = detected_by_ace(s)
            entry["color_hex"] = ace_color_hex(s)
            slots.append(entry)
        return {
            "enabled": self.enabled,
            "connected": bool(self.client and not self.client.dead),
            "loaded_slot": self.loaded_slot,
            "feed_assist": bool(self.feed_assist),
            "feed_assist_slot": self.assist_slot,
            "slot_states": dict((str(k + 1), v) for k, v in self.slot_states.items()),
            "calibration_needed": dict(
                (str(i + 1), i not in self.gate_lengths)
                for i in range(4)),
            "gate_lengths": dict(
                (str(k + 1), v) for k, v in self.gate_lengths.items()),
            # Legacy alias for ace.html: gate lengths only.
            "slot_lengths": dict(
                (str(k + 1), v) for k, v in self.gate_lengths.items()),
            "park_length": self.park,
            "park_feed_lengths": dict(
                (str(k + 1), v)
                for k, v in self.park_feed_lengths.items()),
            "status": result.get("status"),
            "temp": result.get("temp"),
            "dryer": result.get("dryer_status"),
            "slots": slots,
        }

def load_config(config):
    return Ace(config)
