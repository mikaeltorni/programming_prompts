"""hotkey_capture.py - shared interactive press-to-capture hotkey engine.

This is the single source of truth for the configurable-hotkey experience every
setup repository consumes (it is not hard-coded to any one repo). A user picks a
component to install and then *presses* the keys they want: modifier keys (Ctrl,
Alt, Super, Shift — including left and right physical keys) toggle on repeat
press and may be pressed one at a time; a single non-modifier press becomes the
key. Simultaneous chord reports replace held modifiers via
:meth:`HotkeyBinding.set_modifiers_from_chord`. The capture overlay shows
separate **Modifiers** and **Key** fields that update live. The Backspace key
removes the most recent input. When the binding is confirmed it is converted to
the canonical GTK accelerator (``<Super><Shift>s``) that ``gsettings`` expects.

Two capture flavours are supported:

* keyboard accelerators (the default) — the key is a normal keyboard key and the
  result is a GTK accelerator string;
* pointer/mouse triggers (``mouse_mode``) — used by the window-placement tiling
  service, where the "key" is a mouse Back/Forward button. Because a terminal
  installer may not be able to receive the physical side buttons, the keyboard
  ``F`` and ``B`` keys stand in for Forward and Back respectively.

The pure state machine (:class:`HotkeyBinding`), the accelerator conversion and
the conflict detection are all import-safe and unit-tested. The evdev capture
driver is a thin best-effort I/O layer that degrades to the caller's default
when no input device can be read (for example a non-interactive install).

Components (this file is a thin facade; the owners live in sibling modules
resolved relative to this file's directory, so the flat exported layout in
``.installer-support`` works unchanged):
  - hotkey_vocabulary.py: MODIFIER_ALIASES / MODIFIER_ORDER / evdev / Kitty maps.
  - hotkey_binding.py: HotkeyBinding + token_for_evdev_key.
  - hotkey_accelerator.py: to_gnome_accelerator / normalize_accelerator /
    display_accelerator / normalize_modifier / add_modifier_to_accelerator /
    find_conflicts / describe_conflicts.
  - hotkey_config.py: _read_config_value / _set_config_value.
  - hotkey_tty.py: TtyAction / TtyInputParser / CaptureOverlay /
    capture_binding_tty (press-to-capture on a raw TTY).
  - hotkey_evdev.py: capture_binding (evdev press-to-capture driver, best effort).
  - hotkey_cli.py: main (CLI entrypoint used by hotkey_capture.sh).

Usage:
  python3 hotkey_capture.py accel super+shift+s        # -> <Shift><Super>s
  python3 hotkey_capture.py capture --label screenshot --default '<Shift><Super>s' --single-key
"""

from __future__ import annotations

from logging_utils import get_logger, log_call

# --- vocabulary (hotkey_vocabulary.py) -------------------------------------
from hotkey_vocabulary import (
    EVDEV_BACK_KEYS,
    EVDEV_CANCEL_KEYS,
    EVDEV_CONFIRM_KEYS,
    EVDEV_MODIFIERS,
    EVDEV_MOUSE_BUTTONS,
    EVDEV_NAMED_KEYS,
    KITTY_MOD_ALT,
    KITTY_MOD_CTRL,
    KITTY_MOD_SHIFT,
    KITTY_MOD_SUPER,
    KITTY_MODIFIER_KEY_CODES,
    MODIFIER_ALIASES,
    MODIFIER_DISPLAY,
    MODIFIER_ORDER,
    MOUSE_TRIGGER_EVENT,
    _CSI_FINAL_BYTE,
)

# --- binding state machine (hotkey_binding.py) ------------------------------
from hotkey_binding import HotkeyBinding, token_for_evdev_key

# --- accelerator conversion and conflicts (hotkey_accelerator.py) ----------
from hotkey_accelerator import (
    _GTK_MODIFIER_RE,
    _read_conflict_candidates,
    add_modifier_to_accelerator,
    describe_conflicts,
    display_accelerator,
    find_conflicts,
    normalize_accelerator,
    normalize_modifier,
    to_gnome_accelerator,
)

# --- persisted field storage (hotkey_config.py) ------------------------------
from hotkey_config import _read_config_value, _set_config_value

# --- raw-TTY press-to-capture (hotkey_tty.py) --------------------------------
from hotkey_tty import (
    _CAPTURE_OVERLAY_LINES,
    _KITTY_KB_FLAG_DISAMBIGUATE,
    _KITTY_KB_FLAG_REPORT_ALL_KEYS,
    _KITTY_KEYBOARD_POP,
    _KITTY_KEYBOARD_PUSH,
    _REBIND_BOX_LINES,
    CaptureOverlay,
    TtyAction,
    TtyInputParser,
    _parse_kitty_u_params,
    _read_tty_byte,
    _transcript_line,
    apply_tty_action,
    capture_binding_tty,
    kitty_key_token,
    kitty_keyboard_protocol,
    kitty_modifier_bits,
    parse_csi_sequence,
    parse_tty_byte,
    raw_tty,
)

# --- evdev capture driver (hotkey_evdev.py) ----------------------------------
from hotkey_evdev import (
    _event_keyname,
    _finalize,
    _open_input_devices,
    capture_binding,
)

# --- CLI entrypoint (hotkey_cli.py) ------------------------------------------
from hotkey_cli import build_parser, main

LOGGER = get_logger("hotkey_capture", "hotkey_capture.log")

__all__ = [
    "EVDEV_BACK_KEYS",
    "EVDEV_CANCEL_KEYS",
    "EVDEV_CONFIRM_KEYS",
    "EVDEV_MODIFIERS",
    "EVDEV_MOUSE_BUTTONS",
    "EVDEV_NAMED_KEYS",
    "HotkeyBinding",
    "KITTY_MOD_ALT",
    "KITTY_MOD_CTRL",
    "KITTY_MOD_SHIFT",
    "KITTY_MOD_SUPER",
    "KITTY_MODIFIER_KEY_CODES",
    "LOGGER",
    "MODIFIER_ALIASES",
    "MODIFIER_DISPLAY",
    "MODIFIER_ORDER",
    "MOUSE_TRIGGER_EVENT",
    "TtyAction",
    "TtyInputParser",
    "CaptureOverlay",
    "add_modifier_to_accelerator",
    "apply_tty_action",
    "build_parser",
    "capture_binding",
    "capture_binding_tty",
    "describe_conflicts",
    "display_accelerator",
    "find_conflicts",
    "kitty_key_token",
    "kitty_keyboard_protocol",
    "kitty_modifier_bits",
    "main",
    "normalize_accelerator",
    "normalize_modifier",
    "parse_csi_sequence",
    "parse_tty_byte",
    "raw_tty",
    "to_gnome_accelerator",
    "token_for_evdev_key",
]


if __name__ == "__main__":
    raise SystemExit(main())
