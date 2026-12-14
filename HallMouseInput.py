"""HallMouseInput: mouse steering with analog pedals for vJoy (Windows)."""
import ctypes, json, math, os, sys, threading, time
import tkinter as tk
from tkinter import ttk
from ctypes import byref, sizeof, c_void_p, c_uint32, c_int32, c_uint16
import hall

BASE = dict(rotation=900.0, sens=6.0, pedal_sens=20.0, steer_curve=1.0, center=0.0,
            dead=3.0, curve=1.0, mouse_pedals=True)
# name shown, default: a Windows key code, "pad:xx" for an analog input, or None
ACTIONS = {"throttle": ("Throttle", 0x57), "brake": ("Brake", 0x53), "toggle": ("Start / stop", 0x77),
           "recenter": ("Recenter", 0x0D), "1": ("Button 1", 0x01), "2": ("Button 2", 0x02),
           "3": ("Button 3", 0x04), "4": ("Button 4", None), "5": ("Button 5", None),
           "6": ("Button 6", None), "7": ("Button 7", None), "8": ("Button 8", None)}
PEDALS = ("throttle", "brake")
NAMES = {1: "Left click", 2: "Right click", 4: "Middle click", 5: "Mouse 4", 6: "Mouse 5", 8: "Backspace",
         9: "Tab", 13: "Enter", 32: "Space", 33: "Page Up", 34: "Page Down", 37: "Left", 38: "Up", 39: "Right",
         40: "Down", 160: "Left Shift", 161: "Right Shift", 162: "Left Ctrl", 163: "Right Ctrl",
         164: "Left Alt", 165: "Right Alt"}


def bind_name(b):
    if b is None:
        return "Not set"
    if isinstance(b, str):
        kind, name = b.split(":", 1)
        return ("Hall " if kind == "hall" else "Pad ") + name.upper()
    if 48 <= b <= 90:
        return chr(b)
    if 112 <= b <= 135:
        return "F%d" % (b - 111)
    return NAMES.get(b, "Key %d" % b)


# Starting points only; tune in game and press Save.
PRESETS = {
    "F1": dict(BASE),
    "Assetto Corsa": dict(BASE, sens=4.0),
    "BeamNG.drive": dict(BASE, sens=5.0, steer_curve=1.2),
    "Euro Truck Simulator 2": dict(BASE, sens=3.0, steer_curve=1.3),
}
SAVE_FILE = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "mouse_wheel.json")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def shape(raw, dead_pct, curve):
    """Pedal travel 0..1 with a deadzone at both ends, then a response curve."""
    d = dead_pct / 100.0
    return clamp((raw - d) / (1 - 2 * d), 0.0, 1.0) ** curve


def to_axis(amount):
    """0..1 to the vJoy range 1..32768."""
    return int(round(1 + clamp(amount, 0.0, 1.0) * 32767))


def analog_bind(b, reader):
    """A letter, digit or Space bound to a pedal uses its Hall depth when available."""
    if reader.ok and isinstance(b, int) and (b == 32 or 48 <= b <= 90):
        return "hall:" + bind_name(b)
    return b


class Engine:
    """Pure steering/pedal logic, no Windows calls."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.steer = self.pedal = self.throttle = self.brake = self.kt = self.kb = 0.0

    def step(self, s, dt, dx, dy, recenter, thr=(0.0, False), brk=(0.0, False)):
        """thr and brk are (analog travel 0..1, digital key held)."""
        self.steer = clamp(self.steer + dx * s["sens"] / 16383.0 * 900.0 / s["rotation"], -1.0, 1.0)
        if s["center"] and not dx:  # self-centering, % of full lock per second
            back = s["center"] / 100.0 * dt
            self.steer = math.copysign(max(abs(self.steer) - back, 0.0), self.steer)
        if recenter:
            self.steer = self.pedal = 0.0
        self.pedal = clamp(self.pedal - dy * s["pedal_sens"] / 16383.0, -1.0, 1.0) if s["mouse_pedals"] else 0.0
        self.kt = clamp(self.kt + (4 if thr[1] else -6) * dt, 0.0, 1.0)
        self.kb = clamp(self.kb + (5 if brk[1] else -8) * dt, 0.0, 1.0)
        self.throttle = max(self.pedal, self.kt, shape(thr[0], s["dead"], s["curve"]))
        self.brake = max(-self.pedal, self.kb, shape(brk[0], s["dead"], s["curve"]))

    def steering_out(self, s):
        return math.copysign(abs(self.steer) ** s["steer_curve"], self.steer)


# ---------------------------------------------------------------- Windows side
class MSG(ctypes.Structure):
    _fields_ = [("hwnd", c_void_p), ("message", c_uint32), ("wParam", ctypes.c_size_t),
                ("lParam", ctypes.c_ssize_t), ("time", c_uint32), ("x", c_int32), ("y", c_int32)]

class RIDEV(ctypes.Structure):
    _fields_ = [("page", c_uint16), ("usage", c_uint16), ("flags", c_uint32), ("hwnd", c_void_p)]

class RAWMOUSE_INPUT(ctypes.Structure):
    _fields_ = [("type", c_uint32), ("size", c_uint32), ("device", c_void_p), ("wparam", ctypes.c_size_t),
                ("flags", c_uint16), ("_pad", c_uint16), ("buttons", c_uint16), ("data", ctypes.c_int16),
                ("raw", c_uint32), ("dx", c_int32), ("dy", c_int32), ("extra", c_uint32)]

class XSTATE(ctypes.Structure):
    _fields_ = [("packet", c_uint32), ("buttons", c_uint16), ("lt", ctypes.c_ubyte),
                ("rt", ctypes.c_ubyte), ("sticks", ctypes.c_int16 * 4)]


class Mouse:
    """Raw Input: keeps working while a game hides or locks the cursor."""
    def __init__(self):
        u = self.u = ctypes.windll.user32
        u.CreateWindowExW.restype = c_void_p
        u.CreateWindowExW.argtypes = [c_uint32, ctypes.c_wchar_p, ctypes.c_wchar_p, c_uint32] + \
            [ctypes.c_int] * 4 + [c_void_p] * 4
        u.PeekMessageW.argtypes = [c_void_p, c_void_p, c_uint32, c_uint32, c_uint32]
        u.DispatchMessageW.argtypes = [c_void_p]
        u.GetRawInputData.argtypes = [c_void_p, c_uint32, c_void_p, c_void_p, c_uint32]
        hwnd = u.CreateWindowExW(0, "Static", "raw", 0, 0, 0, 0, 0, c_void_p(-3), None, None, None)
        dev = RIDEV(1, 2, 0x100, hwnd)  # mouse, receive in background
        if not hwnd or not u.RegisterRawInputDevices(byref(dev), 1, sizeof(dev)):
            raise OSError("Could not read the mouse")

    def read(self):
        dx = dy = wheel = 0
        msg = MSG()
        while self.u.PeekMessageW(byref(msg), None, 0, 0, 1):
            if msg.message == 0x00FF:
                r, n = RAWMOUSE_INPUT(), c_uint32(sizeof(RAWMOUSE_INPUT))
                got = self.u.GetRawInputData(c_void_p(msg.lParam), 0x10000003, byref(r), byref(n), 8 + 2 * sizeof(c_void_p))
                if got != 0xFFFFFFFF and r.type == 0:
                    if not r.flags & 1:  # relative movement only
                        dx, dy = dx + r.dx, dy + r.dy
                    if r.buttons & 0x400 and r.data > 0:
                        wheel = 1
            self.u.DispatchMessageW(byref(msg))
        return dx, dy, wheel


class VJoy:
    def __init__(self, rid=1):
        paths = [os.path.join(os.getenv("ProgramFiles", r"C:\Program Files"), "vJoy", "x64", "vJoyInterface.dll"),
                 os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "vJoyInterface.dll")]
        path = next((p for p in paths if os.path.exists(p)), None)
        if not path:
            raise OSError("vJoy not found. Install vJoy, then start again.")
        self.d, self.id = ctypes.CDLL(path), rid
        if not self.d.vJoyEnabled():
            raise OSError("vJoy is disabled. Enable it in Configure vJoy.")
        if not self.d.AcquireVJD(rid):
            raise OSError("vJoy device 1 is busy or missing. Close FreePIE and check Configure vJoy.")
        if not all(self.d.GetVJDAxisExist(rid, a) for a in (0x30, 0x31, 0x32)):
            self.close()
            raise OSError("Enable axes X, Y and Z in Configure vJoy.")

    def axis(self, usage, amount):
        self.d.SetAxis(c_int32(to_axis(amount)), self.id, usage)

    def button(self, n, down):
        self.d.SetBtn(int(down), self.id, ctypes.c_ubyte(n))

    def close(self):
        self.d.RelinquishVJD(self.id)


class Worker(threading.Thread):
    def __init__(self, settings, binds):
        super().__init__(daemon=True)
        self.settings, self.engine, self.binds = settings, Engine(), binds
        self.capture, self.changed = None, None
        self.hall = hall.Reader(hall.BRANDS[0])
        self.active, self.quit = False, False
        self.status, self.pad_found, self.sweep = "Starting", False, None

    def listen(self, key, pads):
        c = self.capture
        action = c["action"]
        down = [vk for vk in range(1, 255) if vk not in (16, 17, 18) and key(vk)]
        analog = next((n for n, v in sorted(pads.items()) if v > 0.6), None)  # hall: sorts before pad:
        if not c.get("armed"):  # wait until everything is released
            c["armed"] = not down and not analog
            return
        if down and "key" not in c:
            c["key"], c["at"] = down[0], time.perf_counter()
        if c.get("key") == 27:
            result = None
        elif action in PEDALS and analog:
            result = analog
        elif "key" in c and (action not in PEDALS or time.perf_counter() - c["at"] > 0.8):
            result = c["key"]  # pedals wait briefly in case the key is also analog
        else:
            return
        self.binds[action], self.capture, self.changed = result, None, action

    def set_keyboard(self, brand):
        self.hall.quit = True
        self.hall = hall.Reader(brand)
        self.hall.start()

    def run(self):
        joy = None
        try:
            ctypes.windll.winmm.timeBeginPeriod(1)
            mouse, joy = Mouse(), VJoy()
            key = lambda vk: bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
            try:
                xinput = ctypes.windll.xinput1_4
            except OSError:
                xinput = ctypes.windll.xinput9_1_0
            last, was = time.perf_counter(), False
            while not self.quit:
                time.sleep(0.004)
                now = time.perf_counter()
                dt, last = now - last, now
                dx, dy, wheel = mouse.read()
                pads = {}  # analog inputs from any XInput controller
                self.pad_found = False
                for i in range(4):
                    state = XSTATE()
                    if xinput.XInputGetState(i, byref(state)) == 0:
                        self.pad_found = True
                        found = {"pad:rt": state.rt / 255, "pad:lt": state.lt / 255}
                        for n, v in zip(("lx", "ly", "rx", "ry"), state.sticks):
                            found["pad:%s+" % n], found["pad:%s-" % n] = v / 32767, -v / 32767
                        for n, v in found.items():
                            pads[n] = max(pads.get(n, 0.0), v)
                pads.update(self.hall.values)
                s, e, b = self.settings, self.engine, self.binds
                held = lambda a: isinstance(b[a], int) and key(b[a])
                def pedal(a):
                    src = analog_bind(b[a], self.hall)
                    return (pads.get(src, 0.0), False) if isinstance(src, str) else (0.0, held(a))
                if self.capture:
                    self.active = False
                    self.listen(key, pads)
                    was = True  # do not toggle on the key just bound
                else:
                    toggle = held("toggle")
                    if toggle and not was:
                        self.active = not self.active
                    was = toggle
                if self.active:
                    e.step(s, dt, dx, dy, wheel or held("recenter"), pedal("throttle"), pedal("brake"))
                else:
                    e.reset()
                out = {0x30: (e.steering_out(s) + 1) / 2, 0x31: e.throttle, 0x32: e.brake}
                if self.sweep:  # move one axis so a game can detect it
                    axis, start = self.sweep
                    t = now - start
                    if t > 6:
                        self.sweep = None
                    elif t > 3:
                        move = abs(math.sin((t - 3) * math.pi))
                        out[axis] = 0.5 + move / 2 if axis == 0x30 else move
                for axis, value in out.items():
                    joy.axis(axis, value)
                for i in range(1, 9):
                    joy.button(i, self.active and held(str(i)))
                if self.capture:
                    self.status = "Press a key for %s (analog keys: all the way down). Esc clears." % ACTIONS[self.capture["action"]][0]
                else:
                    state_text = "Driving." if self.active else "Stopped."
                    self.status = "%s Start/stop: %s" % (state_text, bind_name(b["toggle"]))
        except Exception as ex:
            self.status = str(ex)
        finally:
            if joy:
                joy.close()


# ---------------------------------------------------------------- UI
BG, PANEL, TEXT, STEER, GO, STOP = "#20242b", "#2b313b", "#eef1f5", "#ffd23f", "#3ddc84", "#ff5a4e"


def load():
    profiles = {k: dict(v) for k, v in PRESETS.items()}
    binds = {k: v[1] for k, v in ACTIONS.items()}
    brand = hall.BRANDS[0]
    try:
        with open(SAVE_FILE) as f:
            data = json.load(f)
        for name, prof in data.get("profiles", data).items():
            profiles[name] = dict(BASE, **prof)
        brand = data.get("keyboard", brand)
        binds.update({k: v for k, v in data.get("binds", {}).items() if k in binds})
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return profiles, binds, brand


class App:
    def __init__(self, root):
        self.root = root
        self.profiles, self.binds, self.brand = load()
        self.settings = dict(BASE)
        root.title("HallMouseInput")
        folder = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        self.logo = tk.PhotoImage(file=os.path.join(folder, "logo.png"))
        self.small_logo = self.logo.subsample(5)
        root.iconphoto(True, self.logo)
        root.configure(bg=BG)
        root.resizable(False, False)
        st = ttk.Style(root)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=TEXT, fieldbackground=PANEL, font=("Segoe UI", 10))
        st.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)])
        st.map("TButton", background=[("active", "#3a4250")])
        f = ttk.Frame(root, padding=14)
        f.grid()
        self.view = tk.Canvas(f, width=380, height=170, bg=PANEL, highlightthickness=0)
        self.view.grid(columnspan=3)
        self.status = ttk.Label(f, wraplength=370)
        self.status.grid(columnspan=3, pady=8)

        ttk.Label(f, text="Game").grid(row=2, column=0, sticky="w")
        self.game = ttk.Combobox(f, values=list(self.profiles), width=24)
        self.game.grid(row=2, column=1, sticky="we")
        self.game.bind("<<ComboboxSelected>>", lambda e: self.pick())
        ttk.Button(f, text="Save", command=self.save).grid(row=2, column=2)
        self.mouse_pedals = tk.BooleanVar()
        ttk.Checkbutton(f, text="Mouse up/down controls gas and brake", variable=self.mouse_pedals,
                        command=lambda: self.settings.update(mouse_pedals=self.mouse_pedals.get())
                        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=4)

        self.sliders = {}
        rows = [("rotation", "Wheel rotation (deg)", 180, 1080), ("sens", "Steering sensitivity", 1, 20), ("steer_curve", "Steering curve", 0.5, 2.5),
                ("center", "Auto-center (%/s)", 0, 200), ("pedal_sens", "Mouse pedal speed", 5, 60),
                ("dead", "Analog deadzone (%)", 0, 20), ("curve", "Analog pedal curve", 0.5, 2.5)]
        for r, (k, label, lo, hi) in enumerate(rows, 4):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=2)
            var = tk.DoubleVar()
            num = ttk.Label(f, width=6, anchor="e")
            var.trace_add("write", lambda *a, k=k, v=var, n=num: (
                self.settings.__setitem__(k, round(v.get(), 2)), n.config(text=round(v.get(), 1))))
            ttk.Scale(f, from_=lo, to=hi, variable=var, length=200).grid(row=r, column=1, padx=8)
            num.grid(row=r, column=2)
            self.sliders[k] = var

        bind = ttk.Frame(f)
        bind.grid(row=11, columnspan=3, pady=(10, 0))
        ttk.Label(bind, text="Bind in game (moves after 3 s):").pack(side="left")
        for name, axis in (("Steer", 0x30), ("Gas", 0x31), ("Brake", 0x32)):
            ttk.Button(bind, text=name, width=6,
                       command=lambda a=axis: setattr(self.worker, "sweep", (a, time.perf_counter()))).pack(side="left", padx=2)
        ttk.Label(f, text="Scroll up also recenters.").grid(row=12, columnspan=3, pady=(8, 0))

        panel = ttk.Frame(root, padding=(0, 14, 14, 14))
        panel.grid(row=0, column=1, sticky="n")
        ttk.Label(panel, image=self.small_logo).grid(columnspan=2)
        ttk.Label(panel, text="Click a binding, then press a key").grid(columnspan=2, pady=(2, 6))
        self.bind_buttons = {}
        for r, (action, (label, _)) in enumerate(ACTIONS.items(), 2):
            ttk.Label(panel, text=label).grid(row=r, column=0, sticky="w", padx=(0, 10))
            btn = ttk.Button(panel, width=14, command=lambda a=action: setattr(self.worker, "capture", {"action": a}))
            btn.grid(row=r, column=1, pady=1)
            self.bind_buttons[action] = btn
        ttk.Button(panel, text="Start / stop",
                   command=lambda: setattr(self.worker, "active", not self.worker.active)
                   ).grid(columnspan=2, sticky="we", pady=(10, 0))

        ttk.Label(panel, text="Hall effect keyboard").grid(columnspan=2, pady=(10, 2))
        self.keyboard = ttk.Combobox(panel, values=hall.BRANDS, state="readonly")
        self.keyboard.grid(columnspan=2, sticky="we")
        self.keyboard.bind("<<ComboboxSelected>>", lambda e: self.choose())

        self.game.set(next(iter(self.profiles)))
        self.pick()
        self.worker = Worker(self.settings, self.binds)
        self.worker.start()
        self.keyboard.set(self.brand)
        self.worker.set_keyboard(self.brand)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.draw()

    def choose(self):
        self.brand = self.keyboard.get()
        self.worker.set_keyboard(self.brand)
        self.save()

    def pick(self):
        p = self.profiles[self.game.get()]
        for k, var in self.sliders.items():
            var.set(p[k])
        self.mouse_pedals.set(p["mouse_pedals"])
        self.settings.update(p)

    def save(self):
        name = self.game.get().strip()
        if not name:
            return
        self.profiles[name] = dict(self.settings)
        self.game["values"] = list(self.profiles)
        try:
            with open(SAVE_FILE, "w") as f:
                json.dump({"profiles": self.profiles, "binds": self.binds, "keyboard": self.brand}, f, indent=2)
        except OSError as ex:
            self.worker.status = "Could not save: %s" % ex

    def draw(self):
        c, e, w = self.view, self.worker.engine, self.worker
        c.delete("all")
        degrees = e.steer * self.settings["rotation"] / 2
        angle = math.radians(degrees)
        c.create_oval(60, 20, 200, 160, outline=TEXT, width=12)
        for spoke in (math.pi / 2, -math.pi / 2, math.pi):
            a = spoke + angle
            c.create_line(130, 90, 130 + 62 * math.sin(a), 90 - 62 * math.cos(a), fill=TEXT, width=8)
        c.create_oval(130 + 70 * math.sin(angle) - 7, 90 - 70 * math.cos(angle) - 7,
                      130 + 70 * math.sin(angle) + 7, 90 - 70 * math.cos(angle) + 7, fill=STEER, outline="")
        c.create_text(30, 154, text="%d\u00b0" % degrees, fill=TEXT)
        for x, value, color, name in ((250, e.brake, STOP, "Brake"), (310, e.throttle, GO, "Gas")):
            c.create_rectangle(x, 20, x + 34, 140, outline="#4a5362")
            c.create_rectangle(x, 140 - 120 * value, x + 34, 140, fill=color, outline="")
            c.create_text(x + 17, 154, text="%s %d" % (name, value * 100), fill=TEXT)
        text = w.status
        if w.changed:
            if w.changed in PEDALS and self.binds[w.changed] is not None:
                self.mouse_pedals.set(False)
                self.settings["mouse_pedals"] = False
            w.changed = None
            self.save()
        for action, btn in self.bind_buttons.items():
            src = self.binds[action]
            btn.config(text=bind_name(analog_bind(src, w.hall) if action in PEDALS else src))
        uses_pad = any(str(self.binds[a]).startswith("pad:") for a in PEDALS)
        if uses_pad and w.is_alive() and not w.pad_found:
            text += " No gamepad found."
        if w.hall.status:
            text += " " + w.hall.status
        self.status.config(text=text)
        self.root.after(30, self.draw)

    def close(self):
        self.worker.quit = self.worker.hall.quit = True
        self.worker.join(timeout=1)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
