#!/usr/bin/env python3
"""Mock test: fake ACE serial + fake Klipper, no hardware."""
import json, struct, sys
sys.path.insert(0, ".")
import ace as ace_mod

class FakeSerial:
    def __init__(self):
        self.buf = b""
        self.sent = []
        self.slots = [
            {"status": "ready", "sku": "", "type": "",
             "color": [0, 0, 0], "rfid": 1},
            {"status": "ready", "sku": "EXAMPLE-SKU", "type": "PLA",
             "color": [114, 225, 21], "rfid": 2},
            {"status": "empty", "sku": "", "type": "",
             "color": [0, 0, 0], "rfid": 0},
            {"status": "empty", "sku": "", "type": "",
             "color": [0, 0, 0], "rfid": 0},
        ]
        self.dryer = "stop"
        self.eject_after_polls = None
        self.polls_since_unwind = 0
        self.setter_sticks_form = 2
        self.setter_seen = 0
        self.rescan_reads = False
        self.fail_next_write = False
        # Simulate ACE still feeding/unwinding after calculated
        # length/speed time: get_status reports busy/feeding for
        # this many polls after each move, then ready.
        self.busy_after_move = 0
        self.busy_polls = 0
        self.busy_slot = 0
        self.busy_slot_status = "feeding"
    def reset_input_buffer(self):
        self.buf = b""
    def flush(self):
        pass
    def close(self):
        pass
    def write(self, frame):
        if self.fail_next_write:
            self.fail_next_write = False
            raise OSError(5, "Input/output error")
        size = struct.unpack("<H", frame[2:4])[0]
        obj = json.loads(frame[4:4+size].decode())
        self.sent.append(obj)
        method, rid = obj["method"], obj["id"]
        params = obj.get("params") or {}
        code = 0
        if method == "get_status":
            if self.eject_after_polls is not None:
                self.polls_since_unwind += 1
                if self.polls_since_unwind >= self.eject_after_polls:
                    self.slots[0]["status"] = "empty"
                    self.eject_after_polls = None
            slots = [dict(s) for s in self.slots]
            ace_status = "ready"
            if self.busy_polls > 0:
                self.busy_polls -= 1
                ace_status = "busy"
                slots[self.busy_slot]["status"] = \
                    self.busy_slot_status
            result = {"status": ace_status, "temp": 25,
                      "dryer_status": {
                          "status": self.dryer,
                          "target_temp": 45 if self.dryer == "drying"
                          else 0},
                      "slots": slots}
            reply = {"id": rid, "code": 0, "result": result}
        elif method == "drying":
            self.dryer = "drying"
            reply = {"id": rid, "code": 0, "result": {}}
        elif method == "drying_stop":
            assert "params" not in obj, "drying_stop must have NO params"
            self.dryer = "stop"
            reply = {"id": rid, "code": 0, "result": {}}
        elif method == "unwind_filament":
            if params.get("length", 0) >= 3000:
                self.eject_after_polls = 3
                self.polls_since_unwind = 0
            if self.rescan_reads:
                s = self.slots[params["index"]]
                s.update({"sku": "EXAMPLE-SKU", "type": "PLA",
                          "color": [114, 225, 21], "rfid": 2})
            reply = {"id": rid, "code": 0, "result": {}}
        elif method == "set_filament_info":
            self.setter_seen += 1
            if self.setter_seen == self.setter_sticks_form:
                s = self.slots[params["index"]]
                s["type"] = params["type"]
                c = params["color"]
                s["color"] = [c["R"], c["G"], c["B"]] \
                    if isinstance(c, dict) else list(c)
            reply = {"id": rid, "code": 0, "result": {}}
        else:
            reply = {"id": rid, "code": code, "result": {}}
        if method in ("feed_filament", "unwind_filament") \
                and self.busy_after_move:
            self.busy_polls = self.busy_after_move
            self.busy_slot = params.get("index", 0)
            self.busy_slot_status = "feeding" \
                if method == "feed_filament" else "unwinding"
        payload = json.dumps(reply).encode()
        self.buf += (b"\xff\xaa" + struct.pack("<H", len(payload))
                     + payload
                     + struct.pack("<H", ace_mod.crc16(payload))
                     + b"\xfe")
    def read(self, n):
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

class FakeError(Exception):
    pass

class FakeGcmd:
    def __init__(self, params=None):
        self.params = params or {}
        self.messages = []
    def get_int(self, name, default=0, minval=None, maxval=None):
        return int(self.params.get(name, default))
    def get(self, name, default=""):
        return str(self.params.get(name, default))
    def respond_info(self, msg):
        self.messages.append(msg)
    @property
    def error(self):
        return FakeError

class FakeGcode:
    error = FakeError
    def __init__(self):
        self.commands = {}
        self.messages = []
        self.scripts = []
    def register_command(self, name, fn, desc=None):
        self.commands[name] = fn
    def respond_info(self, msg):
        self.messages.append(msg)
    def run_script_from_command(self, script):
        self.scripts.append(script)

class FakeHall:
    def __init__(self):
        self.diameter = -0.31
    def get_status(self, eventtime):
        return {"Diameter": self.diameter, "Raw": 11060,
                "is_active": False}

class FakeExtruder:
    def __init__(self):
        self.temperature = 220.0
        self.target = 220.0
        self.can_extrude = True
    def get_status(self, eventtime):
        return {"temperature": self.temperature,
                "target": self.target,
                "can_extrude": self.can_extrude}

class FakeToolhead:
    def __init__(self):
        self.homed_axes = "xyz"
        self.position = [95.0, 324.0, 35.0, 0.0]
    def get_status(self, eventtime):
        return {"homed_axes": self.homed_axes,
                "position": list(self.position),
                "axis_maximum": [305.0, 324.0, 305.0, 0.0],
                "max_accel": 10000.0}

class FakePrintStats:
    def get_status(self, eventtime):
        return {"state": "standby"}

class FakeSaveVars:
    def __init__(self):
        self.allVariables = {}

class FakeReactor:
    def __init__(self):
        self.paused_until = []
    def monotonic(self):
        return 0.0
    def pause(self, until):
        self.paused_until.append(until)

class FakePrinter:
    def __init__(self):
        self.objects = {"gcode": FakeGcode(),
                        "hall_filament_width_sensor": FakeHall(),
                        "extruder": FakeExtruder(),
                        "print_stats": FakePrintStats(),
                        "toolhead": FakeToolhead(),
                        "save_variables": FakeSaveVars()}
        self.handlers = {}
    def lookup_object(self, name):
        if name not in self.objects:
            raise Exception("unknown object " + name)
        return self.objects[name]
    def register_event_handler(self, name, fn):
        self.handlers[name] = fn
    def get_reactor(self):
        if not hasattr(self, "reactor"):
            self.reactor = FakeReactor()
        return self.reactor

class FakeConfig:
    def __init__(self, printer):
        self.printer = printer
        self.values = {}
    def get_printer(self):
        return self.printer
    def get(self, name, default=None):
        return self.values.get(name, default)
    def getint(self, name, default=0, minval=None, maxval=None):
        return int(self.values.get(name, default))

def make_ace():
    printer = FakePrinter()
    ace = ace_mod.Ace(FakeConfig(printer))
    fake = FakeSerial()
    ace.client = ace_mod.AceClient(fake)
    ace.enabled = True
    ace._sleep = lambda seconds: None
    return ace, fake, printer

def methods(fake):
    return [s["method"] for s in fake.sent]

def main():
    # frame + stock drying_stop form
    frame = ace_mod.build_frame(7, "drying_stop")
    size = struct.unpack("<H", frame[2:4])[0]
    assert json.loads(frame[4:4+size]) == {"id": 7,
                                           "method": "drying_stop"}
    # detected / unknown color rules
    assert ace_mod.detected_by_ace(
        {"status": "ready", "rfid": 2, "type": "PLA",
         "color": [114, 225, 21]})
    assert not ace_mod.detected_by_ace(
        {"status": "ready", "rfid": 1, "type": "",
         "color": [0, 0, 0]})
    assert ace_mod.ace_color_hex(
        {"status": "ready", "rfid": 1, "type": "",
         "color": [0, 0, 0]}) is None
    assert ace_mod.ace_color_hex(
        {"status": "ready", "rfid": 2, "type": "PLA",
         "color": [0, 0, 0]}) == "#000000"

    # calibration load: hall trips on 3rd poll -> stop_feed, recorded
    ace, fake, printer = make_ace()
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]
    real_hall = ace._hall_diameter
    def hall_after_feed():
        feeds = [s for s in fake.sent
                 if s["method"] == "feed_filament"]
        if feeds:
            polls[0] += 1
            if polls[0] >= 4:  # 1 pre-check + 3 feed polls
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_after_feed
    gcmd = FakeGcmd({"SLOT": 1})
    ace.cmd_load(gcmd)
    assert "stop_feed_filament" in methods(fake), methods(fake)
    assert ace.gate_lengths[0] == 100, ace.gate_lengths  # 3*.5*50
    assert any("SAVE_VARIABLE VARIABLE=ace_slot1_gate_length VALUE=100"
               in s for s in printer.objects["gcode"].scripts)
    assert ace.loaded_slot == 0
    feeds = [x["params"] for x in fake.sent
             if x["method"] == "feed_filament"]
    assert feeds[-1]["length"] == 100, feeds  # extra_to_extruder
    assert feeds[-1]["speed"] == 10, feeds
    # slow extruder E pull while ACE extra-feeds (hot extruder)
    joined = "\n".join(printer.objects["gcode"].scripts)
    assert "G1 E30 F180" in joined, joined

    # remembered load: margin fast (0 here, 75<100) then creep trips
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 700
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]
    real_hall = ace._hall_diameter
    def hall_creep():
        feeds = [s for s in fake.sent
                 if s["method"] == "feed_filament"]
        if len(feeds) >= 2:
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_creep
    ace.cmd_load(FakeGcmd({"SLOT": 1}))
    feeds = [s["params"] for s in fake.sent
             if s["method"] == "feed_filament"]
    assert feeds[0]["length"] == 600 and feeds[0]["speed"] == 50
    assert feeds[1]["speed"] == 10, feeds  # creep
    assert feeds[2]["length"] == 100, feeds  # extra to gears
    assert ace.gate_lengths[0] > 600

    # eject: long unwind, stop on empty, NO extra pull
    ace, fake, printer = make_ace()
    ace.cmd_eject(FakeGcmd({"SLOT": 1}))
    unwinds = [s["params"] for s in fake.sent
               if s["method"] == "unwind_filament"]
    assert len(unwinds) == 1 and unwinds[0]["length"] == 3000, unwinds
    assert "stop_unwind_filament" in methods(fake)

    # manual setter: form 1 does not stick, form 2 does; detected skip
    ace, fake, printer = make_ace()
    gcmd = FakeGcmd({"SLOT": 1, "TYPE": "PLA", "COLOR": "00FF00"})
    ace.cmd_set_slot(gcmd)
    assert fake.setter_seen == 2
    assert any("PASS with form 2" in m for m in gcmd.messages)
    gcmd = FakeGcmd({"SLOT": 2, "TYPE": "PETG", "COLOR": "FF0000"})
    ace.cmd_set_slot(gcmd)
    assert fake.setter_seen == 2  # detected slot untouched
    assert any("detected by RFID" in m for m in gcmd.messages)

    # RFID rotation rescan: 500mm feed/unwind, tag reads on unwind
    ace, fake, printer = make_ace()
    fake.rescan_reads = True
    ace.cmd_rfid_rescan(FakeGcmd({"SLOT": 1}))
    moves = [(s["method"], s["params"]["length"]) for s in fake.sent
             if s["method"] in ("feed_filament", "unwind_filament")]
    assert moves == [("feed_filament", 500),
                     ("unwind_filament", 500)], moves
    assert "refresh_filament_info" not in methods(fake)

    # EIO reconnect: first write dies, reopen, retry succeeds
    fake = FakeSerial()
    fake.fail_next_write = True
    reopened = [0]
    def reconnect():
        reopened[0] += 1
        return fake
    client = ace_mod.AceClient(fake, reconnect=reconnect)
    orig_sleep = ace_mod.time.sleep
    ace_mod.time.sleep = lambda seconds: None
    try:
        reply = client.call("get_status")
    finally:
        ace_mod.time.sleep = orig_sleep
    assert ace_mod._ok(reply) and reopened[0] == 1

    # dryer stock form through command
    ace, fake, printer = make_ace()
    fake.dryer = "drying"
    ace.cmd_dryer_stop(FakeGcmd())
    assert "drying_stop" in methods(fake)


    # parked same-slot reload: creep only, no remembered full feed
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 1175
    ace.slot_states[0] = "parked"
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]; real_hall = ace._hall_diameter
    def hall_parked():
        if [x for x in fake.sent if x["method"] == "feed_filament"]:
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_parked
    ace.cmd_load(FakeGcmd({"SLOT": 1}))
    feeds = [x["params"] for x in fake.sent
             if x["method"] == "feed_filament"]
    assert [f["length"] for f in feeds][0] == 900, feeds  # park 1000 - margin 100
    assert feeds[-1]["length"] == 100, feeds and ace.slot_states[0] == "loaded"
    assert ace.gate_lengths[0] == 1175, ace.gate_lengths  # parked actual must not overwrite gate
    assert ace.park_feed_lengths[0] == 75  # early trip estimate, ace.park_feed_lengths
    # state must save as nested-quoted literal VALUE="'loaded'";
    # bare VALUE="loaded" is stripped by Klipper to loaded and
    # SAVE_VARIABLE fails "Unable to parse 'loaded' as a literal"
    assert any("ace_slot1_state VALUE=\"'loaded'\"" in x
               for x in printer.objects["gcode"].scripts), \
        printer.objects["gcode"].scripts
    import ast as _ast
    for _s in printer.objects["gcode"].scripts:
        if "ace_slot" in _s and "_state" in _s:
            _v = _s.split("VALUE=", 1)[1].strip()
            if _v.startswith('"') and _v.endswith('"'):
                _v = _v[1:-1]  # Klipper strips outer double quotes
            assert _ast.literal_eval(_v) in (
                "at_gate", "parked", "loaded"), _s

    # unload parks; second unload no move
    ace._hall_diameter = real_hall
    hall.diameter = -0.31
    ace.cmd_unload(FakeGcmd({"SLOT": 1}))
    assert ace.slot_states[0] == "parked" and ace.loaded_slot == -1
    scripts = printer.objects["gcode"].scripts
    # standalone unload: stock cut/dock/purge, heat stays on:
    # no M603/M604 cool-down, target never lowered to 120
    joined = "\n".join(scripts)
    assert "MULTI_COLOR_CUT_FILAMENT" not in joined, scripts
    assert "MOVE_TO_TRASH" not in joined, scripts
    assert joined.count("G1 Y5 F3000") == 2, scripts  # direct cut
    assert "G1 X305 F9000" in joined and "G1 X56 F12000" in joined
    assert not any(x.startswith(("G28", "G29", "_CG28"))
                   or "BED_MESH" in x for x in joined.splitlines())
    assert not any(x.startswith("M603") or x.startswith("M604")
                   for x in joined.splitlines()), scripts
    assert "M104 S120" not in joined and "M106 S255" not in joined
    assert joined.count("M104 S220") >= 2, scripts
    assert "G1 E50 F200" in joined, scripts  # 55mm unload purge
    assert "M109 S220" in joined, scripts
    # unload disables and does not re-enable (prior load enabled)
    assert scripts.count("DISABLE_ALL_SENSOR") == 2, scripts
    assert scripts.count("ENABLE_ALL_SENSOR") == 1, scripts
    assert scripts.index("ENABLE_ALL_SENSOR") < \
        len(scripts) - 1 - scripts[::-1].index(
            "DISABLE_ALL_SENSOR"), scripts
    n = len(fake.sent)
    ace.cmd_unload(FakeGcmd({"SLOT": 1}))
    assert len(fake.sent) == n

    # change slot: parked old already past merge, left alone
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 1175; ace.gate_lengths[1] = 700
    ace.slot_states[0] = "parked"
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]; real_hall = ace._hall_diameter
    def hall_change():
        feeds = [x for x in fake.sent if x["method"] == "feed_filament"]
        if len(feeds) >= 2:
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_change
    ace.cmd_change(FakeGcmd({"SLOT": 2}))
    # standalone change, old parked: no cut, dock/purge after load
    scripts = printer.objects["gcode"].scripts
    joined = "\n".join(scripts)
    assert "MULTI_COLOR_CUT_FILAMENT" not in joined, scripts
    assert "MOVE_TO_TRASH" not in joined, scripts
    assert "G1 Y5 F3000" not in joined, scripts  # parked: no cut
    assert joined.count("G1 X95 F12000") == 1, scripts  # trash
    assert "G1 E120 F300" in joined, scripts  # 125mm load purge
    assert "M104 S120" not in joined, scripts
    moves = [(x["method"], x["params"]["index"],
              x["params"]["length"]) for x in fake.sent
             if x["method"] in ("feed_filament", "unwind_filament")]
    assert not [m for m in moves if m[0] == "unwind_filament"], moves
    assert moves[0][0] == "feed_filament" and moves[0][1] == 1, moves
    assert moves[-1] == ("feed_filament", 1, 100), moves  # extra
    assert ace.slot_states[0] == "parked"
    assert ace.slot_states[1] == "loaded"

    # eject clears parked state
    ace, fake, printer = make_ace()
    ace.slot_states[0] = "parked"
    ace.cmd_eject(FakeGcmd({"SLOT": 1}))
    assert ace.slot_states[0] == "at_gate"

    # auto-retry: enabled disconnected, retry loop connects when ACE appears
    ace, fake, printer = make_ace()
    ace.client = None; ace.enabled = True
    attempts = [0]
    def flaky_connect():
        attempts[0] += 1
        if attempts[0] >= 2:
            ace.client = ace_mod.AceClient(fake)
            return True
        return False
    ace._connect = flaky_connect
    import threading as _t
    orig_wait = ace._retry_stop.wait
    ace._retry_stop.wait = lambda timeout: attempts[0] >= 2
    ace._retry_loop()
    assert attempts[0] == 2 and ace.client is not None

    # persisted state reload
    ace, fake, printer = make_ace()
    printer.objects["save_variables"].allVariables = {
        "ace_slot3_length": 425, "ace_slot3_gate_length": 1175, "ace_slot3_state": "parked",
        "ace_loaded_slot": -1}
    ace._load_saved_state()
    assert ace.slot_states[2] == "parked"
    assert ace.gate_lengths[2] == 1175  # legacy 425 NOT gate


    # recalibrate: clears at-gate length, refuses parked, all-lanes
    ace, fake, printer = make_ace()
    ace.gate_lengths = {0: 1100, 2: 1175}
    ace.cmd_recalibrate(FakeGcmd({"SLOT": 1}))
    assert 0 not in ace.gate_lengths and ace.gate_lengths[2] == 1175
    assert any("ace_slot1_gate_length VALUE=0" in x
               for x in printer.objects["gcode"].scripts)
    ace.slot_states[2] = "parked"
    try:
        ace.cmd_recalibrate(FakeGcmd({"SLOT": 3}))
        raise AssertionError("parked recalibrate must refuse")
    except FakeError:
        pass
    assert ace.gate_lengths[2] == 1175
    ace.slot_states[2] = "at_gate"
    ace.cmd_recalibrate(FakeGcmd({"SLOT": 0}))
    assert ace.gate_lengths == {}
    st = ace.get_status(0)
    assert all(st["calibration_needed"].values())
    assert st["slot_states"]["3"] == "at_gate"

    # slicer toolchange from loaded (STOCK=0): ACE only, QIDI
    # change gcode already cut/docked/flushes -- no M603/M604
    ace, fake, printer = make_ace()
    ace.gate_lengths = {0: 1175, 1: 700}
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.85
    polls = [0]; real_hall = ace._hall_diameter
    def hall_tc():
        feeds = [x for x in fake.sent if x["method"] == "feed_filament"]
        if feeds:
            polls[0] += 1
            if polls[0] >= 2:
                hall.diameter = 1.85
            return real_hall()
        # during old-slot unwind hall clears
        if [x for x in fake.sent if x["method"] == "unwind_filament"]:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_tc
    ace.cmd_change(FakeGcmd({"SLOT": 2, "STOCK": 0}))
    scripts = printer.objects["gcode"].scripts
    assert not any(x.startswith("M603") or x.startswith("M604")
                   or "MULTI_COLOR_CUT" in x or "MOVE_TO_TRASH" in x
                   or x.startswith(("G28", "G29", "_CG28"))
                   for x in "\n".join(scripts).splitlines()), scripts
    moves = [(x["method"], x["params"]["index"],
              x["params"]["length"]) for x in fake.sent
             if x["method"] in ("feed_filament", "unwind_filament")]
    assert moves[0][0] == "unwind_filament" and moves[0][1] == 0, moves
    assert ace.slot_states[0] == "parked"
    assert ace.slot_states[1] == "loaded"
    # standalone change from loaded: cut/dock/purge before ACE
    # unwind, dock/purge after ACE load, heat stays at TEMP;
    # cold unload heats to stock_temp and holds it
    ace, fake, printer = make_ace()
    ace.gate_lengths = {0: 1175, 1: 700}
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.85
    polls = [0]; real_hall = ace._hall_diameter
    def hall_stock_change():
        if [x for x in fake.sent if x["method"] == "feed_filament"]:
            polls[0] += 1
            if polls[0] >= 2:
                hall.diameter = 1.85
            return real_hall()
        if [x for x in fake.sent if x["method"] == "unwind_filament"]:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_stock_change
    ace.cmd_change(FakeGcmd({"SLOT": 2, "TEMP": 210}))
    scripts = printer.objects["gcode"].scripts
    joined = "\n".join(scripts)
    assert "MULTI_COLOR_CUT_FILAMENT" not in joined, scripts
    assert "MOVE_TO_TRASH" not in joined, scripts
    assert joined.count("G1 Y5 F3000") == 2, scripts
    assert joined.count("G1 X95 F12000") == 1, scripts
    assert "M104 S110" not in joined and "M106 S255" not in joined
    assert joined.count("M104 S210") >= 4, scripts
    assert joined.index("G1 X305 F9000") < \
        joined.rindex("G1 X95 F12000")
    assert ace.slot_states[0] == "parked"
    assert ace.slot_states[1] == "loaded"
    ace, fake, printer = make_ace()
    ext = printer.objects["extruder"]
    ext.temperature = 40.0; ext.can_extrude = False
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.85
    real_hall = ace._hall_diameter
    def hall_unload_cold():
        if [x for x in fake.sent if x["method"] == "unwind_filament"]:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_unload_cold
    ace.cmd_unload(FakeGcmd({"SLOT": 1}))
    scripts = printer.objects["gcode"].scripts
    joined = "\n".join(scripts)
    assert "MULTI_COLOR_CUT_FILAMENT" not in joined, scripts
    assert joined.count("G1 Y5 F3000") == 2, scripts
    assert "M104 S220" in joined and "M104 S120" not in joined
    assert "E-5" not in joined, scripts  # cold: no retract
    assert ace.slot_states[0] == "parked"

    # _sleep must reactor.pause, never block with time.sleep
    # (blocking starved MCU timers: "Timer too close" shutdown)
    ace, fake, printer = make_ace()
    ace2 = ace_mod.Ace(FakeConfig(printer))
    ace2._sleep(0.5)
    assert printer.get_reactor().paused_until == [0.5]

    # direct cut refuses unhomed, never homes/bed-levels itself
    ace, fake, printer = make_ace()
    printer.objects["toolhead"].homed_axes = "xy"
    try:
        ace._run_stock_unload(FakeGcmd({}))
        raise AssertionError("unhomed cut must refuse")
    except FakeError:
        pass
    assert printer.objects["gcode"].scripts == []


    # initial T (print start, no cut block): full direct
    # cut/trash/purge change even though T passes STOCK=0
    ace, fake, printer = make_ace()
    ace.gate_lengths = {0: 1275, 1: 1280}
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.86
    real_hall = ace._hall_diameter
    def hall_initial():
        if [x for x in fake.sent if x["method"] == "feed_filament"]:
            hall.diameter = 1.85
        elif [x for x in fake.sent
              if x["method"] == "unwind_filament"]:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_initial
    ace.cmd_print_tool(FakeGcmd({"T": 1}))  # ACTIVATE_SPOOL_FOR_TOOL
    ace.cmd_change(FakeGcmd({"SLOT": 2, "STOCK": 0}))  # initial T1
    joined = "\n".join(printer.objects["gcode"].scripts)
    assert joined.count("G1 Y5 F3000") == 2, joined  # cut once
    assert "G1 E50 F200" in joined, joined  # unload fragment purge
    assert "G1 E120 F300" in joined, joined  # load purge clears color
    assert "M104 S120" not in joined and "M106 S255" not in joined
    # sensor guard: disable before cut/unwind, enable after load
    assert joined.index("DISABLE_ALL_SENSOR") < \
        joined.index("G1 Y5 F3000"), joined
    assert joined.index("ENABLE_ALL_SENSOR") > \
        joined.index("G1 E120 F300"), joined
    assert not ace._sensors_disabled
    assert ace.slot_states[0] == "parked"
    assert ace.slot_states[1] == "loaded"

    # mid-print exact Cube sequence: TOOL_CHANGE_START, CUT,
    # TRASH, UNLOAD_T, T, slicer flush (external), CLEAR_FLUSH,
    # CLEAR_OOZE, TOOL_CHANGE_END -- cut once, own 125 purge
    # after T load before slicer flush (tan never purged when
    # relying on flush alone, lane4 tip short of gears)
    ace, fake, printer = make_ace()
    ace.gate_lengths = {0: 1280, 1: 1275}
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.86
    real_hall = ace._hall_diameter
    ace._hall_diameter = hall_initial
    ace.cmd_tool_change_start(FakeGcmd({"F": 0, "T": 1}))
    ace.cmd_cut(FakeGcmd({"SLOT": 1}))  # CUT_FILAMENT T=0
    ace.cmd_trash(FakeGcmd())  # MOVE_TO_TRASH direct
    ace.cmd_unload_gate(FakeGcmd({"SLOT": 1}))  # UNLOAD_T0
    assert ace.slot_states[0] == "parked"
    ace.cmd_change(FakeGcmd({"SLOT": 2, "STOCK": 0}))  # T1
    ace.cmd_clear_flush(FakeGcmd())  # CLEAR_FLUSH
    ace.cmd_clear_flush(FakeGcmd())  # CLEAR_OOZE
    ace.cmd_tool_change_end(FakeGcmd())
    joined = "\n".join(printer.objects["gcode"].scripts)
    assert joined.count("G1 Y5 F3000") == 2, joined  # no double cut
    assert joined.count("G1 E120 F300") == 1, joined  # own purge
    assert "G1 E30 F180" in joined, joined  # E pull during extra
    # Slicer prints M83 relative; our scripts must never flip to
    # M82 absolute or flush/tan E moves go near-zero/backwards
    # (Cube 2026-12-26 gears barely moved, filament_used flat).
    assert "M82" not in joined, joined
    assert "M83" in joined, joined
    assert "G1 E50 F200" not in joined, joined
    assert "MOVE_TO_TRASH" not in joined, joined
    assert "DISABLE_ALL_SENSOR" not in joined, joined
    assert "ENABLE_ALL_SENSOR" not in joined, joined
    assert not any(x.startswith(("G28", "G29", "_CG28"))
                   for x in joined.splitlines()), joined
    moves = [(x["method"], x["params"]["index"])
             for x in fake.sent
             if x["method"] in ("feed_filament", "unwind_filament")]
    assert moves[0] == ("unwind_filament", 0), moves
    assert ("feed_filament", 1) in moves, moves
    assert ace.slot_states[1] == "loaded"
    assert not ace._toolchange_active and ace._cut_done_slot is None
    # MOVE_TO_TRASH passthrough when ACE off
    ace.enabled = False
    ace.cmd_trash(FakeGcmd())
    assert printer.objects["gcode"].scripts[-1] == "MOVE_TO_TRASH"
    # slicer command macros exist in ace.cfg
    import pathlib as _pl
    cfg = (_pl.Path(__file__).parent / "ace.cfg").read_text()
    for name in ("CUT_FILAMENT", "UNLOAD_T0", "UNLOAD_T1",
                 "UNLOAD_T2", "UNLOAD_T3", "TOOL_CHANGE_START",
                 "TOOL_CHANGE_END", "CLEAR_FLUSH", "CLEAR_OOZE",
                 "UNLOAD_FILAMENT", "ACTIVATE_SPOOL_FOR_TOOL"):
        assert "[gcode_macro %s]" % name in cfg, name
    # ACE_CHANGE must not Jinja-check hall: template renders
    # before execution, pre-load empty hall errored mid-print
    # before feeding (Cube 2026-12-26). ace.py checks after feed.
    change = cfg.split("[gcode_macro ACE_CHANGE]")[1] \
        .split("[gcode_macro")[0]
    assert "action_raise_error" not in change, change
    assert "hall_filament_width_sensor" not in change, change
    assert "ACE_CMD_CHANGE" in change, change

    # sensor guard: standalone load disables first, enables last;
    # unload/eject/error leave disabled; already-loaded no-op
    ace, fake, printer = make_ace()
    hall = printer.objects["hall_filament_width_sensor"]
    real_hall = ace._hall_diameter
    def hall_guard():
        moves = [x["method"] for x in fake.sent
                 if x["method"] in ("feed_filament",
                                    "unwind_filament")]
        if moves and moves[-1] == "feed_filament":
            hall.diameter = 1.85
        elif moves:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_guard
    ace.cmd_load(FakeGcmd({"SLOT": 1, "LENGTH": 100}))
    scripts = printer.objects["gcode"].scripts
    assert scripts[0] == "DISABLE_ALL_SENSOR", scripts
    assert scripts[-1] == "ENABLE_ALL_SENSOR", scripts
    assert not ace._sensors_disabled
    # already loaded: no movement, no sensor toggle
    n = len(scripts)
    ace.cmd_load(FakeGcmd({"SLOT": 1}))
    assert len(printer.objects["gcode"].scripts) == n
    # unload: disable, never enable
    printer.objects["gcode"].scripts = []
    ace.cmd_unload(FakeGcmd({"SLOT": 1}))
    scripts = printer.objects["gcode"].scripts
    assert "DISABLE_ALL_SENSOR" in scripts, scripts
    assert "ENABLE_ALL_SENSOR" not in scripts, scripts
    assert ace._sensors_disabled
    # eject: disable, never enable
    ace, fake, printer = make_ace()
    ace.cmd_eject(FakeGcmd({"SLOT": 1}))
    scripts = printer.objects["gcode"].scripts
    assert scripts[0] == "DISABLE_ALL_SENSOR", scripts
    assert "ENABLE_ALL_SENSOR" not in scripts, scripts
    assert ace._sensors_disabled
    # load error (hall never trips): disable, no enable
    ace, fake, printer = make_ace()
    try:
        ace.cmd_load(FakeGcmd({"SLOT": 1, "LENGTH": 100}))
        raise AssertionError("load without hall trip must error")
    except FakeError:
        pass
    scripts = printer.objects["gcode"].scripts
    assert "DISABLE_ALL_SENSOR" in scripts, scripts
    assert "ENABLE_ALL_SENSOR" not in scripts, scripts
    assert ace._sensors_disabled


    # ACTIVATE_SPOOL_FOR_TOOL before PRINT_START, nothing loaded,
    # unhomed: ACE load only (sensors off/on, hall present for
    # PRINT_START enable), purge pending; initial T purges 125mm
    ace, fake, printer = make_ace()
    ace.gate_lengths[1] = 700
    printer.objects["toolhead"].homed_axes = ""
    printer.objects["extruder"].can_extrude = False  # cold
    hall = printer.objects["hall_filament_width_sensor"]
    real_hall = ace._hall_diameter
    def hall_print_tool():
        moves = [x["method"] for x in fake.sent
                 if x["method"] in ("feed_filament",
                                    "unwind_filament")]
        if moves and moves[-1] == "feed_filament":
            hall.diameter = 1.85
        elif moves:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_print_tool
    ace.cmd_print_tool(FakeGcmd({"T": 1}))
    assert ace.slot_states[1] == "loaded" and ace.loaded_slot == 1
    assert ace._print_purge_pending == 1
    scripts = printer.objects["gcode"].scripts
    assert scripts[0] == "DISABLE_ALL_SENSOR", scripts
    assert scripts[-1] == "ENABLE_ALL_SENSOR", scripts
    joined = "\n".join(scripts)
    assert "G1 E120 F300" not in joined, scripts  # purge pending
    assert "G1 E30 F180" not in joined, scripts  # cold: no E pull
    assert "G1 Y5 F3000" not in joined, scripts  # no cut unhomed
    assert not ace._sensors_disabled
    # PRINT_START homes/heats/enables, initial T1: purge only
    printer.objects["toolhead"].homed_axes = "xyz"
    printer.objects["gcode"].scripts = []
    n = len(fake.sent)
    ace.cmd_change(FakeGcmd({"SLOT": 2, "STOCK": 0}))
    assert len(fake.sent) == n  # no ACE feed, already loaded
    joined = "\n".join(printer.objects["gcode"].scripts)
    assert "G1 E120 F300" in joined, joined  # 125mm purge
    assert "M104 S120" not in joined, joined  # heat stays on
    assert ace._print_purge_pending is None
    assert not ace._sensors_disabled

    # ACTIVATE already-loaded and ACE-off: strict no-ops
    ace, fake, printer = make_ace()
    ace.slot_states[1] = "loaded"; ace.loaded_slot = 1
    printer.objects["hall_filament_width_sensor"].diameter = 1.85
    ace.cmd_print_tool(FakeGcmd({"T": 1}))
    # already loaded: no movement, but feed assist armed for print
    assert [x["method"] for x in fake.sent] == ["start_feed_assist"], fake.sent
    assert fake.sent[0]["params"] == {"index": 1}
    assert printer.objects["gcode"].scripts == []
    fake.sent = []
    ace.enabled = False
    ace.slot_states[1] = "at_gate"; ace.loaded_slot = -1
    ace.cmd_print_tool(FakeGcmd({"T": 1}))
    assert fake.sent == [], fake.sent
    assert printer.objects["gcode"].scripts == []

    # ACTIVATE homed, nothing loaded: full load+purge immediately
    ace, fake, printer = make_ace()
    ace.gate_lengths[1] = 700
    hall = printer.objects["hall_filament_width_sensor"]
    real_hall = ace._hall_diameter
    ace._hall_diameter = hall_print_tool
    ace.cmd_print_tool(FakeGcmd({"T": 1}))
    joined = "\n".join(printer.objects["gcode"].scripts)
    assert "G1 E120 F300" in joined, joined
    assert ace._print_purge_pending is None
    assert ace.slot_states[1] == "loaded"

    # ACTIVATE other lane loaded + unhomed: defer, no movement
    ace, fake, printer = make_ace()
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    printer.objects["toolhead"].homed_axes = ""
    ace.cmd_print_tool(FakeGcmd({"T": 1}))
    assert fake.sent == [], fake.sent
    assert printer.objects["gcode"].scripts == []
    assert ace._print_purge_pending is None

    # remembered length is NOT a cap: tail pulled farther back,
    # hall trips only in extra chunk; remembered updates to actual
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 700
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]; real_hall = ace._hall_diameter
    def hall_far():
        feeds = [x for x in fake.sent
                 if x["method"] == "feed_filament"]
        if len(feeds) >= 3:  # fast, creep, then extra chunk
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_far
    ace.cmd_load(FakeGcmd({"SLOT": 1}))
    feeds = [x["params"] for x in fake.sent
             if x["method"] == "feed_filament"]
    assert [f["length"] for f in feeds[:3]] == [600, 300, 500], feeds
    assert ace.gate_lengths[0] == 975, ace.gate_lengths  # actual
    assert ace.slot_states[0] == "loaded"

    # parked distance is NOT a cap either: tail at gate, not merge
    ace, fake, printer = make_ace()
    ace.slot_states[0] = "parked"
    ace.gate_lengths[0] = 1675
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]; real_hall = ace._hall_diameter
    def hall_far_parked():
        feeds = [x for x in fake.sent
                 if x["method"] == "feed_filament"]
        if len(feeds) >= 3:
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_far_parked
    ace.cmd_load(FakeGcmd({"SLOT": 1}))
    feeds = [x["params"] for x in fake.sent
             if x["method"] == "feed_filament"]
    assert [f["length"] for f in feeds[:3]] == [900, 300, 500], feeds
    assert ace.gate_lengths[0] == 1675, ace.gate_lengths  # gate unchanged
    assert ace.park_feed_lengths[0] == 1275, ace.park_feed_lengths
    assert ace.slot_states[0] == "loaded"

    # wait-ready: ACE still feeding after calculated time.
    # cmd_feed must poll get_status until ACE+slot ready before
    # declaring done, and log the move reply code.
    ace, fake, printer = make_ace()
    fake.busy_after_move = 3
    gcmd = FakeGcmd({"SLOT": 1, "LENGTH": 100})
    ace.cmd_feed(gcmd)
    sent = methods(fake)
    move_at = sent.index("feed_filament")
    # 3 busy polls + 1 ready poll after the move, no early done
    assert sent[move_at + 1:] == ["get_status"] * 4, sent
    assert any("feed_filament slot 1" in m and "reply code=0" in m
               for m in gcmd.messages), gcmd.messages
    assert any("ready after feed past hall" in m
               for m in gcmd.messages), gcmd.messages

    # wait-ready between load chunks: busy after every chunk,
    # next feed only after ready polls; hall trips in extra chunk
    ace, fake, printer = make_ace()
    fake.busy_after_move = 2
    ace.gate_lengths[0] = 700
    hall = printer.objects["hall_filament_width_sensor"]
    polls = [0]; real_hall = ace._hall_diameter
    def hall_busy_chunks():
        feeds = [x for x in fake.sent
                 if x["method"] == "feed_filament"]
        if len(feeds) >= 3:
            polls[0] += 1
            if polls[0] >= 3:
                hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_busy_chunks
    gcmd = FakeGcmd({"SLOT": 1})
    ace.cmd_load(gcmd)
    seq = methods(fake)
    feed_at = [i for i, m in enumerate(seq)
               if m == "feed_filament"]
    assert len(feed_at) == 4, seq  # fast, creep, extra chunk, gears
    for a, b in zip(feed_at, feed_at[1:]):
        between = seq[a + 1:b]
        # ready polls (and stop on hall trip) between chunks
        assert between.count("get_status") >= 3, seq
    assert sum("reply code=0" in m for m in gcmd.messages) >= 4
    assert ace.slot_states[0] == "loaded"

    # park-only unwind: gate length 1675 must not become one
    # long pull. Hall never clears (other lane/fragment):
    # clear phase caps at extra+300=400 in 25mm chunks, errors,
    # no park unwind after, lane not ejected.
    # park_length 1000 per the maintainer 2026-12-26.
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 1675
    ace.slot_states[0] = "loaded"; ace.loaded_slot = 0
    printer.objects["hall_filament_width_sensor"].diameter = 1.85
    try:
        ace.cmd_unload(FakeGcmd({"SLOT": 1}))
        raise AssertionError("unload with hall stuck must error")
    except FakeError:
        pass
    unwinds = [x["params"]["length"] for x in fake.sent
               if x["method"] == "unwind_filament"]
    assert unwinds == [25] * 16, unwinds
    assert ace.slot_states[0] == "loaded"

    # fixed retract: parked tail still hitting hall, pull 100
    ace, fake, printer = make_ace()
    assert ace.park == 1000, ace.park
    ace.slot_states[2] = "parked"
    fake.slots[2]["status"] = "ready"
    ace.cmd_retract(FakeGcmd({"SLOT": 3, "LENGTH": 100}))
    unwinds = [(x["params"]["index"], x["params"]["length"])
               for x in fake.sent
               if x["method"] == "unwind_filament"]
    assert unwinds == [(2, 100)], unwinds
    assert ace.slot_states[2] == "parked"

    # parked but hall sees filament (tail sticking out): unload
    # re-parks (25mm clear chunks + 1000 backoff), no cut, gate kept
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 1675
    ace.slot_states[0] = "parked"
    hall = printer.objects["hall_filament_width_sensor"]
    hall.diameter = 1.85
    real_hall = ace._hall_diameter
    def hall_repark():
        if [x for x in fake.sent if x["method"] == "unwind_filament"]:
            hall.diameter = -0.31
        return real_hall()
    ace._hall_diameter = hall_repark
    ace.cmd_unload(FakeGcmd({"SLOT": 1}))
    unwinds = [x["params"]["length"] for x in fake.sent
               if x["method"] == "unwind_filament"]
    assert unwinds == [25, 1000], unwinds
    assert ace.slot_states[0] == "parked"
    assert ace.gate_lengths[0] == 1675
    assert "G1 Y5 F3000" not in "\n".join(
        printer.objects["gcode"].scripts)
    # eject keeps gate path length, state at_gate
    ace, fake, printer = make_ace()
    ace.gate_lengths[0] = 1675
    ace.cmd_eject(FakeGcmd({"SLOT": 1}))
    assert ace.gate_lengths[0] == 1675
    assert ace.slot_states[0] == "at_gate"

    # feed assist ALL lanes: load arms start_feed_assist {index}
    # before purge, unload stops it before unwind, eject stops
    for slot in (1, 2, 3, 4):
        ace, fake, printer = make_ace()
        for s in fake.slots:
            s["status"] = "ready"
        hall = printer.objects["hall_filament_width_sensor"]
        hall.diameter = -0.31
        real_hall = ace._hall_diameter
        def hall_load():
            if [x for x in fake.sent
                    if x["method"] == "feed_filament"]:
                hall.diameter = 1.85
            return real_hall()
        ace._hall_diameter = hall_load
        ace.cmd_load(FakeGcmd({"SLOT": slot, "TEMP": 220}))
        starts = [x for x in fake.sent
                  if x["method"] == "start_feed_assist"]
        assert starts and starts[-1]["params"] == {"index": slot-1}, starts
        assert ace.assist_slot == slot-1
        assert ace.get_status(0)["feed_assist_slot"] == slot-1
        # already-loaded re-arm is no duplicate
        n = len(fake.sent)
        ace.cmd_change(FakeGcmd({"SLOT": slot}))
        assert not [x for x in fake.sent[n:]
                    if x["method"] == "start_feed_assist"]
        # unload: stop before first unwind
        fake.sent = []
        def hall_unload():
            if [x for x in fake.sent
                    if x["method"] == "unwind_filament"]:
                hall.diameter = -0.31
            return real_hall()
        ace._hall_diameter = hall_unload
        ace.cmd_unload(FakeGcmd({"SLOT": slot, "TEMP": 220}))
        ms = methods(fake)
        assert "stop_feed_assist" in ms, ms
        assert ms.index("stop_feed_assist") < ms.index("unwind_filament"), ms
        assert ace.assist_slot == -1
    # assist failure on load is an error, not silent unassisted
    ace, fake, printer = make_ace()
    hall = printer.objects["hall_filament_width_sensor"]
    real_hall = ace._hall_diameter
    def hall_load2():
        if [x for x in fake.sent if x["method"] == "feed_filament"]:
            hall.diameter = 1.85
        return real_hall()
    ace._hall_diameter = hall_load2
    orig_call = ace.client.call
    def fail_assist(method, params=None, timeout=None):
        if method == "start_feed_assist":
            return {"code": 400, "msg": "InvalidCommand"}
        return orig_call(method, params, timeout=timeout) \
            if timeout else orig_call(method, params)
    ace.client.call = fail_assist
    try:
        ace.cmd_load(FakeGcmd({"SLOT": 1, "TEMP": 220}))
        raise AssertionError("assist failure must error")
    except FakeError:
        pass

    print("mock test PASS")

if __name__ == "__main__":
    main()
