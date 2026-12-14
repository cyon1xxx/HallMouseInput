"""Reads key travel (0..1) straight from Hall effect keyboards. Read-only."""
import os, threading, time

BRANDS = ["None", "Ajazz (AK680 MAX)", "Wooting"]
HID_NAMES = {40: "Enter", 41: "Esc", 42: "Backspace", 43: "Tab", 44: "Space", 79: "Right", 80: "Left",
             81: "Down", 82: "Up", 224: "Ctrl", 225: "Shift", 226: "Alt", 229: "r_Shift"}


def hid_name(code):
    if 4 <= code <= 29:
        return chr(61 + code)
    if 30 <= code <= 39:
        return "1234567890"[code - 30]
    return HID_NAMES.get(code, "HID %d" % code)


def parse_wooting(report, new_protocol):
    """Formats follow WootingKb/wooting-analog-sdk."""
    size, keys = (4 if new_protocol else 3), {}
    for i in range(0, len(report) - size + 1, size):
        b = report[i:i + size]
        if new_protocol:  # matrix, key, flags, value (10 bit)
            code, value = ((b[2] >> 2 & 15) << 8) | b[1], ((b[3] << 2) | (b[2] >> 6)) / 1023
        else:  # key high, key low, value
            code, value = (b[0] << 8) | b[1], b[2] / 255
        if code and value > 0:
            keys["hall:" + hid_name(code)] = min(value, 1.0)
    return keys


class Reader(threading.Thread):
    def __init__(self, brand):
        super().__init__(daemon=True)
        self.brand, self.values, self.status, self.quit = brand, {}, "", False
        self.ok = False  # True while key depth is being read

    def run(self):
        while not self.quit and self.brand != BRANDS[0]:
            try:
                self.ajazz() if self.brand == BRANDS[1] else self.wooting()
            except Exception as ex:
                self.ok, self.values, self.status = False, {}, "Keyboard: %s" % ex
                time.sleep(1)

    def ajazz(self):
        from ajazz.iot import IotDriver
        from ajazz.keyboard import Keyboard, load_layout
        tail = ("AJAZZ Driver", "resources", "app", "iot_driver.exe")
        roots = [os.path.join(os.getenv("LOCALAPPDATA", ""), "Programs"), os.getenv("ProgramFiles", "")]
        paths = [os.getenv("AJAZZ_IOT_DRIVER", "")] + [os.path.join(r, *tail) for r in roots]
        if not IotDriver.is_listening():
            exe = next((p for p in paths if os.path.isfile(p)), None)
            if not exe:
                raise OSError("install the official AJAZZ Driver software first.")
            IotDriver.ensure_running(exe)
        layout = load_layout()
        board = Keyboard(IotDriver(), layout)
        for pid in (0x502D, 0x502F):  # 502D tested upstream; 502F is a variant
            layout["pid"] = pid
            if board.connect():
                break
        else:
            raise OSError("AK680 MAX not found. Connect it by cable.")
        while not self.quit:
            mm = board.read_travel()
            self.values = {"hall:" + k["name"].replace("\n", " ").replace("(space)", "Space"):
                           min(mm[k["index"]] / 3.2, 1.0) for k in layout["keys"]}
            self.status, self.ok = "", True
            time.sleep(0.003)

    def wooting(self):
        import hid
        found = [d for d in hid.enumerate() if d["vendor_id"] in (0x31E3, 0x03EB)
                 and d["usage_page"] in (0xFF53, 0xFF54)]
        if not found:
            raise OSError("Wooting not found.")
        info = min(found, key=lambda d: d["usage_page"])  # prefer the newer FF53 report
        dev = hid.device()
        dev.open_path(info["path"])
        try:
            self.status, self.ok = "", True
            while not self.quit:
                report = dev.read(64, 20)
                if report:  # no report means no change
                    self.values = parse_wooting(report, info["usage_page"] == 0xFF53)
        finally:
            dev.close()
