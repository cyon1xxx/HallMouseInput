"""Press keys and check that the right name and a smooth depth appear. Ctrl+C quits."""
import time
import hall

reader = hall.Reader(hall.BRANDS[1])
reader.start()
last = None
try:
    while True:
        down = ["%s %d%%" % (k[5:], v * 100) for k, v in reader.values.items() if v > 0.08]
        text = reader.status or ", ".join(down) or "(no key pressed)"
        if text != last:
            print(text)
            last = text
        time.sleep(0.1)
except KeyboardInterrupt:
    reader.quit = True
