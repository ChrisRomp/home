import errno
import os
import sys

APP_DIR = "/system/apps/nes"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

native_error = None
try:
    import nescore
except (ImportError, ValueError) as exc:
    native_error = "Native module unavailable: " + str(exc)
    print("NES:", native_error)

badge.mode(HIRES)
screen.fill_rule = image.EVEN_ODD
screen.font = font.nope

BACKGROUND = color.rgb(12, 15, 25)
WHITE = color.rgb(230, 237, 243)
MUTED = color.rgb(139, 148, 158)
ACCENT = color.rgb(63, 220, 155)
ERROR = color.rgb(255, 130, 120)
FRAME_MS = 1000 / 60
MAX_ROM_BYTES = 16 + 512 + 262144 + 131072
SAVE_DIR = "/state/nes"

roms = sorted(
    entry[0] for entry in os.ilistdir("roms")
    if entry[1] == 0x8000 and not entry[0].startswith(".")
    and entry[0].lower().endswith(".nes")
)
selected = 0
running = False
rom_data = None
frame_data = None
frame_image = None
save_path = None
error = native_error
accumulator = 0
last_save = 0
picker_started = None
picker_blocked = True
pending_input = 0
sent_input = 0

DIRECTIONS = (
    (BUTTON_UP, 16), (BUTTON_DOWN, 32),
    (BUTTON_LEFT, 64), (BUTTON_RIGHT, 128),
)
# Printed gamepad labels differ from the firmware's UI action names.
TOUCH_BUTTONS = (
    (BUTTON_BACK, 1), (BUTTON_SELECT, 2),
    (BUTTON_MENU, 4), (BUTTON_HOME, 8),
)


def button_active(button):
    return badge.pressed(button) or badge.held(button)


def button_mask():
    mask = 0
    for button, bit in DIRECTIONS:
        if button_active(button):
            mask |= bit
    for button, bit in TOUCH_BUTTONS:
        if badge.touched(button):
            mask |= bit
    if badge.buttons.pressed(BUTTON_SELECT) or badge.buttons.held(BUTTON_SELECT):
        mask |= 1
    return mask


def save_ram():
    global last_save
    if save_path is None or not nescore.dirty():
        return
    try:
        os.mkdir(SAVE_DIR)
    except OSError as exc:
        if exc.args[0] != errno.EEXIST:
            raise
    data = nescore.sram()
    temporary = save_path + ".tmp"
    with open(temporary, "wb") as file:
        if file.write(data) != len(data):
            raise OSError("Incomplete battery save")
    os.rename(temporary, save_path)
    nescore.saved()
    last_save = badge.ticks


def start_rom():
    global rom_data, frame_data, frame_image, save_path, running
    global error, accumulator, last_save, picker_started, picker_blocked
    global pending_input, sent_input
    if native_error:
        error = native_error
        return
    save_ram()
    with open("roms/" + roms[selected], "rb") as file:
        data = file.read(MAX_ROM_BYTES + 1)
    if len(data) > MAX_ROM_BYTES:
        raise ValueError("ROM is too large for this build")
    if frame_data is None:
        frame_image = image(256, 240, bytearray(256 * 240 * 2), image.RGB565)
        frame_data = frame_image.raw
    nescore.load(data, frame_data)
    rom_data = data
    save_path = SAVE_DIR + "/" + roms[selected] + ".sav" if data[6] & 2 else None
    if save_path:
        try:
            with open(save_path, "rb") as file:
                nescore.restore(file.read(8193))
        except OSError as exc:
            if exc.args[0] != errno.ENOENT:
                raise
    running = True
    error = None
    accumulator = 0
    last_save = badge.ticks
    picker_started = None
    picker_blocked = True
    pending_input = sent_input = 0


def show_error(exc):
    global error, running
    error = str(exc)
    running = False
    print("NES:", error)


def text(message, x, y, pen=WHITE):
    screen.pen = pen
    screen.text(message, x, y)


def draw_picker():
    screen.pen = BACKGROUND
    screen.rectangle(screen.clip)
    text("NES / BADGER", 12, 12, ACCENT)
    text("Touch gamepad | rotate badge to play", 12, 28, MUTED)
    if not roms:
        text("Add .nes files to apps/nes/roms", 12, 60)
    first = max(0, selected - 3)
    for index in range(first, min(first + 5, len(roms))):
        y = 52 + (index - first) * 22
        if index == selected:
            screen.pen = color.rgb(25, 49, 47)
            screen.rectangle(8, y - 3, screen.width - 16, 20)
        text(roms[index][:-4][:36], 16, y, ACCENT if index == selected else WHITE)
    if error:
        for line in range(3):
            text(error[line * 43:(line + 1) * 43], 12, 164 + line * 12, ERROR)
    else:
        text("D-pad: move    A / B: game buttons", 12, 166, MUTED)
        text("Select / Start: matching NES buttons", 12, 180, MUTED)
        text("Hold Select + Start: ROM picker", 12, 194, MUTED)
    text("Up/Down: choose    A or Enter: play", 12, 220, ACCENT)


def draw_input():
    for bit, label, y in ((1, "A", 92), (2, "B", 108), (8, "ST", 124), (4, "SE", 140)):
        text(label, 4, y, ACCENT if sent_input & bit else MUTED)
    x = screen.width - 16
    for bit, dx, dy in ((16, 0, -7), (32, 0, 7), (64, -7, 0), (128, 7, 0)):
        screen.pen = ACCENT if sent_input & bit else MUTED
        screen.rectangle(x + dx - 2, 118 + dy - 2, 5, 5)
    text("PAD", screen.width - 27, 92, MUTED)


def update():
    global selected, running, accumulator, picker_started, picker_blocked
    global pending_input, sent_input
    try:
        if badge.buttons.pressed(BUTTON_HOME):
            save_ram()
        if running:
            picker_chord = badge.touched(BUTTON_MENU) and badge.touched(BUTTON_HOME)
            if not picker_chord:
                picker_started = None
                picker_blocked = False
            elif not picker_blocked:
                if picker_started is None:
                    picker_started = badge.ticks
                if badge.ticks - picker_started >= 1000:
                    save_ram()
                    running = False
                    picker_blocked = True
            if running:
                # Keep a brief press until a native frame can actually consume it.
                pending_input |= button_mask()
                accumulator = min(accumulator + badge.ticks_delta, 100)
                if accumulator >= FRAME_MS:
                    sent_input = pending_input
                    nescore.frame(sent_input)
                    pending_input = 0
                    accumulator -= FRAME_MS
                screen.pen = BACKGROUND
                screen.rectangle(screen.clip)
                screen.blit(frame_image, vec2((screen.width - 256) // 2, 0))
                draw_input()
                if badge.ticks - last_save >= 5000:
                    save_ram()
                return
        if roms:
            if badge.pressed(BUTTON_UP):
                selected = (selected - 1) % len(roms)
            if badge.pressed(BUTTON_DOWN):
                selected = (selected + 1) % len(roms)
            if badge.pressed(BUTTON_BACK) or badge.buttons.pressed(BUTTON_SELECT):
                start_rom()
    except (OSError, ValueError, MemoryError) as exc:
        show_error(exc)
    draw_picker()


def on_exit():
    try:
        save_ram()
    except OSError as exc:
        print("NES: battery save failed on exit:", exc)


run(update)
on_exit()
