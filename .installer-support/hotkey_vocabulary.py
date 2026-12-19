"""hotkey_vocabulary.py - canonical key/modifier vocabulary for the hotkey engine.

Single owner of every static name-to-token map used by the hotkey capture
engine (see ``hotkey_capture.py``): accepted modifier spellings, the canonical
emit order, evdev key/button names, and the Kitty keyboard-protocol codes.
Imported by the binding, accelerator, TTY and evdev modules; import-safe and
free of side effects.
"""

# Accepted spellings for each modifier mapped to the canonical GTK keyword that
# appears inside angle brackets. Comparison is case-insensitive.
MODIFIER_ALIASES = {
    "ctrl": "Control",
    "control": "Control",
    "alt": "Alt",
    "meta": "Alt",
    "super": "Super",
    "win": "Super",
    "windows": "Super",
    "cmd": "Super",
    "shift": "Shift",
}

# Emit modifiers in a stable canonical order regardless of press order so the
# resulting accelerator is deterministic and matches GNOME's own conventions.
MODIFIER_ORDER = ["Control", "Alt", "Super", "Shift"]

# Short display names shown in the "+"-joined live preview.
MODIFIER_DISPLAY = {
    "Control": "Ctrl",
    "Alt": "Alt",
    "Super": "Super",
    "Shift": "Shift",
}

# evdev key names (ecodes.KEY[...] / BTN[...]) mapped to a canonical modifier.
EVDEV_MODIFIERS = {
    "KEY_LEFTCTRL": "Control",
    "KEY_RIGHTCTRL": "Control",
    "KEY_LEFTALT": "Alt",
    "KEY_RIGHTALT": "Alt",
    "KEY_LEFTMETA": "Super",
    "KEY_RIGHTMETA": "Super",
    "KEY_LEFTSHIFT": "Shift",
    "KEY_RIGHTSHIFT": "Shift",
}

# evdev button/key names mapped to the mouse trigger tokens used by mouse_mode.
EVDEV_MOUSE_BUTTONS = {
    "BTN_BACK": "MouseBack",
    "BTN_SIDE": "MouseBack",
    "BTN_FORWARD": "MouseForward",
    "BTN_EXTRA": "MouseForward",
    # Keyboard stand-ins for machines/terminals without side buttons.
    "KEY_B": "MouseBack",
    "KEY_F": "MouseForward",
}

# Mouse trigger token -> the evdev button name the tiler service watches for.
MOUSE_TRIGGER_EVENT = {
    "MouseBack": "BTN_BACK",
    "MouseForward": "BTN_FORWARD",
}

# Named (non-alphanumeric) keyboard keys mapped from evdev names to the GTK
# accelerator key spelling. Anything not listed falls back to the letter/number.
EVDEV_NAMED_KEYS = {
    "KEY_SPACE": "space",
    "KEY_ENTER": "Return",
    "KEY_TAB": "Tab",
    "KEY_ESC": "Escape",
    "KEY_SYSRQ": "Print",
    "KEY_PRINT": "Print",
    "KEY_HOME": "Home",
    "KEY_END": "End",
    "KEY_PAGEUP": "Page_Up",
    "KEY_PAGEDOWN": "Page_Down",
    "KEY_LEFT": "Left",
    "KEY_RIGHT": "Right",
    "KEY_UP": "Up",
    "KEY_DOWN": "Down",
    "KEY_DELETE": "Delete",
    "KEY_INSERT": "Insert",
}

# evdev names that confirm the current binding (accept it as final).
EVDEV_CONFIRM_KEYS = {"KEY_ENTER", "KEY_KPENTER"}
# evdev names that remove the most recent input (the "Back" key from the goal).
EVDEV_BACK_KEYS = {"KEY_BACKSPACE"}
# evdev names that cancel capture and keep the default.
EVDEV_CANCEL_KEYS = {"KEY_ESC"}

# Kitty keyboard-protocol modifier key codes (pressed alone).
KITTY_MODIFIER_KEY_CODES = {
    57417: "Shift",
    57418: "Shift",
    57419: "Alt",
    57420: "Alt",
    57421: "Control",
    57422: "Control",
    57423: "Super",
    57424: "Super",
}

# Kitty ``CSI … ; modifiers u`` bit flags (OR-combined).
KITTY_MOD_SHIFT = 1
KITTY_MOD_ALT = 2
KITTY_MOD_CTRL = 4
KITTY_MOD_SUPER = 8

# CSI final-byte range for an escape sequence.
_CSI_FINAL_BYTE = tuple(range(0x40, 0x80))
