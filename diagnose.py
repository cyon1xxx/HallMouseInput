"""Lists what the AJAZZ helper and Windows see. Read-only."""
import os
from ajazz.iot import IotDriver

lines = []
def say(text):
    print(text)
    lines.append(text)

try:
    tail = ("AJAZZ Driver", "resources", "app", "iot_driver.exe")
    roots = [os.path.join(os.getenv("LOCALAPPDATA", ""), "Programs"), os.getenv("ProgramFiles", "")]
    exe = next((p for p in (os.path.join(r, *tail) for r in roots) if os.path.isfile(p)), None)
    IotDriver.ensure_running(exe)
    devices = IotDriver().list_devices()
    say("AJAZZ helper sees %d device(s)" % len(devices))
    for d in devices:
        say("  VID %04X PID %04X type %s id %s online %s" % (d["vid"], d["pid"], d["devtype"], d["id"], d["online"]))
except Exception as ex:
    say("AJAZZ helper error: %s" % ex)

try:
    import hid
    say("Windows HID devices:")
    for d in hid.enumerate():
        say("  VID %04X PID %04X page %04X %s" % (d["vendor_id"], d["product_id"], d["usage_page"], d["product_string"]))
except Exception as ex:
    say("HID error: %s" % ex)

with open("diagnose.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
input("Saved diagnose.txt. Press Enter to close.")
