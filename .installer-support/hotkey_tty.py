"""hotkey_tty.py - raw-terminal press-to-capture driver used by rebind fields.

Owns the incremental TTY byte parser (:class:`TtyInputParser`,
:func:`parse_tty_byte`, :func:`parse_csi_sequence`), the Kitty keyboard-protocol
decoders, the overlay UI (:class:`CaptureOverlay`) and the interactive
:func:`capture_binding_tty` entry point that turns key presses into a GTK
accelerator (or a canonical modifier name for modifier-only fields).
"""

from __future__ import annotations

import contextlib
import os
import sys
import termios
import tty
from dataclasses import dataclass
from typing import BinaryIO, Iterator, TextIO

from logging_utils import get_logger

from hotkey_accelerator import display_accelerator
from hotkey_binding import HotkeyBinding
from hotkey_vocabulary import (
    KITTY_MOD_ALT,
    KITTY_MOD_CTRL,
    KITTY_MOD_SHIFT,
    KITTY_MOD_SUPER,
    KITTY_MODIFIER_KEY_CODES,
    MODIFIER_ORDER,
    _CSI_FINAL_BYTE,
)

LOGGER = get_logger("hotkey_capture", "hotkey_capture.log")


@dataclass(frozen=True)
class TtyAction:
    """One decoded terminal input action for the capture state machine."""

    kind: str  # mod | sync_mods | key | confirm | cancel | back
    value: str | None = None
    # ``toggle`` for lone modifier presses (``mod`` actions only).
    mod_mode: str = "toggle"
    # ``toggle`` for lone key presses; ``set`` for chord-reported keys.
    key_mode: str = "toggle"
    # Kitty event type: 1=press, 2=repeat, 3=release.
    event_type: int = 1


# Kitty progressive-enhancement flags pushed during TTY capture.
_KITTY_KB_FLAG_DISAMBIGUATE = 1
_KITTY_KB_FLAG_REPORT_ALL_KEYS = 8
_KITTY_KEYBOARD_PUSH = b"\x1b[>9u"
_KITTY_KEYBOARD_POP = b"\x1b[<1u"


def kitty_modifier_bits(bits: int) -> list[str]:
    """Expand Kitty ``CSI u`` modifier bits into canonical modifier names."""
    held: set[str] = set()
    if bits & KITTY_MOD_SHIFT:
        held.add("Shift")
    if bits & KITTY_MOD_ALT:
        held.add("Alt")
    if bits & KITTY_MOD_CTRL:
        held.add("Control")
    if bits & KITTY_MOD_SUPER:
        held.add("Super")
    return [name for name in MODIFIER_ORDER if name in held]


def kitty_key_token(codepoint: int, modifier_bits: int = 0) -> tuple[str, str] | None:
    """Map a Kitty key code and held modifiers to a binding token.

    Returns:
        ``("mod", canonical)`` for a lone modifier press, ``("key", spelling)``
        for a non-modifier key, or ``None`` when the code is not bindable.
    """
    if codepoint in KITTY_MODIFIER_KEY_CODES:
        return ("mod", KITTY_MODIFIER_KEY_CODES[codepoint])
    if 32 <= codepoint <= 126:
        key = chr(codepoint)
        if modifier_bits & KITTY_MOD_SHIFT and len(key) == 1 and key.isalpha():
            key = key.lower()
        return ("key", key.lower() if len(key) == 1 and key.isalpha() else key)
    named = {
        13: "Return",
        27: "Escape",
        9: "Tab",
        32: "space",
        127: "Delete",
    }
    if codepoint in named:
        return ("key", named[codepoint])
    return None


def _parse_kitty_u_params(params: str) -> tuple[int, int, int] | None:
    """Parse Kitty ``CSI … u`` parameters into codepoint, modifier bits, event type."""
    if not params:
        return None
    parts = params.split(";")
    key_field = parts[0]
    key_chunks = key_field.split(":")
    try:
        codepoint = int(key_chunks[0])
    except ValueError:
        return None
    event_type = 1
    if len(key_chunks) > 1 and key_chunks[1] in {"1", "2", "3"}:
        event_type = int(key_chunks[1])
    modifier_bits = 0
    if len(parts) > 1 and parts[1]:
        mod_field = parts[1]
        mod_chunks = mod_field.split(":")
        try:
            modifier_bits = int(mod_chunks[0])
        except ValueError:
            return None
        if len(mod_chunks) > 1 and mod_chunks[1] in {"1", "2", "3"}:
            event_type = int(mod_chunks[1])
    return codepoint, modifier_bits, event_type


def parse_csi_sequence(params: str, final: str) -> list[TtyAction]:
    """Decode one completed CSI sequence into zero or more capture actions."""
    if final == "u":
        parsed = _parse_kitty_u_params(params)
        if parsed is None:
            return []
        codepoint, modifier_bits, event_type = parsed
        if event_type == 3:
            return []
        actions: list[TtyAction] = []
        token = kitty_key_token(codepoint, modifier_bits)
        if token is None:
            return actions
        kind, value = token
        if kind == "mod":
            if event_type == 2:
                return []
            actions.append(
                TtyAction("mod", value, mod_mode="toggle", event_type=event_type)
            )
            return actions
        key_mode = "toggle"
        if modifier_bits:
            mods = kitty_modifier_bits(modifier_bits)
            actions.append(TtyAction("sync_mods", ",".join(mods)))
            key_mode = "set"
        actions.append(TtyAction("key", value, key_mode=key_mode, event_type=event_type))
        return actions
    if final == "~" and params in {"3", "127"}:
        return [TtyAction("back")]
    return []


def parse_tty_byte(chunk: bytes) -> list[TtyAction]:
    """Decode a single raw byte or UTF-8 fragment into capture actions.

    Handles Ctrl/Alt chords, Backspace, Enter, Esc, and Kitty ``CSI u`` reports.
    Multi-byte sequences are accumulated by :class:`TtyInputParser`.
    """
    if not chunk:
        return []
    if chunk in {b"\r", b"\n"}:
        return [TtyAction("confirm")]
    if chunk in {b"\x7f", b"\x08"}:
        return [TtyAction("back")]
    if len(chunk) == 1:
        byte = chunk[0]
        if byte == 0x1B:
            return []
        if 1 <= byte <= 26:
            letter = chr(ord("a") + byte - 1)
            return [
                TtyAction("sync_mods", "Control"),
                TtyAction("key", letter, key_mode="set"),
            ]
        if 32 <= byte <= 126:
            char = chr(byte)
            if char.isupper():
                return [
                    TtyAction("sync_mods", "Shift"),
                    TtyAction("key", char.lower(), key_mode="set"),
                ]
            return [TtyAction("key", char.lower() if char.isalpha() else char)]
    return []


class TtyInputParser:
    """Incremental parser that turns a raw TTY byte stream into :class:`TtyAction`s."""

    def __init__(self) -> None:
        self._buffer = b""
        self._escaping = False

    def feed(self, data: bytes) -> list[TtyAction]:
        """Consume ``data`` and return any fully decoded actions."""
        actions: list[TtyAction] = []
        for byte in data:
            if self._escaping:
                if byte == 0x1B and self._buffer != b"\x1b":
                    actions.extend(self._flush_escape(cancel=False))
                    self._escaping = True
                    self._buffer = b"\x1b"
                    continue
                if self._buffer == b"\x1b":
                    if byte == ord("["):
                        self._buffer = b"\x1b["
                        continue
                    if byte == ord("O"):
                        self._buffer = b"\x1bO"
                        continue
                    actions.extend(self._flush_escape(cancel=True))
                    if 32 <= byte <= 126:
                        actions.append(TtyAction("sync_mods", "Alt"))
                        actions.append(
                            TtyAction(
                                "key",
                                chr(byte).lower() if chr(byte).isalpha() else chr(byte),
                                key_mode="set",
                            )
                        )
                    continue
                self._buffer += bytes((byte,))
                if self._buffer.startswith(b"\x1b[") and len(self._buffer) > 2:
                    if byte in _CSI_FINAL_BYTE:
                        actions.extend(self._flush_csi(final=chr(byte)))
                    continue
                if self._buffer.startswith(b"\x1bO") and len(self._buffer) == 3:
                    actions.extend(self._flush_csi(final=chr(byte)))
                    continue
                continue

            if byte == 0x1B:
                self._escaping = True
                self._buffer = b"\x1b"
                continue

            actions.extend(parse_tty_byte(bytes((byte,))))
        return actions

    def _flush_escape(self, *, cancel: bool) -> list[TtyAction]:
        pending = self._buffer
        self._buffer = b""
        self._escaping = False
        if cancel and pending == b"\x1b":
            return [TtyAction("cancel")]
        return []

    def _flush_csi(self, *, final: str) -> list[TtyAction]:
        raw = self._buffer
        self._buffer = b""
        self._escaping = False
        if raw.startswith(b"\x1b["):
            params = raw[2:-1].decode("ascii", errors="ignore")
            return parse_csi_sequence(params, final)
        if raw.startswith(b"\x1bO") and len(raw) == 3:
            letter = chr(raw[2])
            return [
                TtyAction("key", letter.lower() if letter.isalpha() else letter)
            ]
        return []


def apply_tty_action(
    binding: HotkeyBinding,
    action: TtyAction,
    *,
    single_key: bool = False,
    modifier_only: bool = False,
) -> str | None:
    """Apply one decoded action to ``binding``.

    Returns:
        ``"confirm"`` when Enter should finalize, ``"cancel"`` on Esc,
        ``"back"`` after undo, or ``None`` for ordinary input.
    """
    if action.kind == "confirm":
        return "confirm"
    if action.kind == "cancel":
        return "cancel"
    if action.kind == "back":
        binding.back()
        return "back"
    if action.kind == "sync_mods":
        raw = action.value or ""
        names = [part for part in raw.split(",") if part]
        binding.set_modifiers_from_chord(names)
        return None
    if action.kind == "mod":
        if action.event_type in {2, 3}:
            return None
        if modifier_only:
            binding.clear()
            binding.toggle_modifier(action.value or "")
            return None
        if not single_key:
            binding.toggle_modifier(action.value or "")
        return None
    if action.kind == "key":
        if modifier_only:
            return None
        if action.event_type in {2, 3}:
            return None
        if single_key:
            binding.clear()
        key_name = action.value or ""
        if action.key_mode == "set":
            binding.set_key(key_name)
        else:
            binding.toggle_key(key_name)
        return None
    return None


@contextlib.contextmanager
def raw_tty(stream: BinaryIO) -> Iterator[None]:
    """Put ``stream`` into raw mode for the duration of the context."""
    if not stream.isatty():
        yield
        return
    fd = stream.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


@contextlib.contextmanager
def kitty_keyboard_protocol(out: TextIO) -> Iterator[None]:
    """Enable Kitty keyboard protocol so lone modifier presses are reported."""
    pushed = False
    try:
        if out.isatty():
            out.write(_KITTY_KEYBOARD_PUSH.decode("ascii"))
            out.flush()
            pushed = True
        yield
    finally:
        if pushed:
            out.write(_KITTY_KEYBOARD_POP.decode("ascii"))
            out.flush()


_CAPTURE_OVERLAY_LINES = 3
_REBIND_BOX_LINES = 5


class CaptureOverlay:
    """Fixed-size rebind UI that updates in place and erases itself on exit."""

    def __init__(self, out: TextIO, *, box_lines: int = 0) -> None:
        self.out = out
        self.box_lines = box_lines
        self._overlay_drawn = False

    def draw_box(self, label: str, current_display: str, *, modifier: bool = False) -> None:
        """Render the bordered rebind header once (five lines)."""
        title = "Rebind modifier" if modifier else "Rebind hotkey"
        print("", file=self.out, flush=True)
        print("  ┌─ " + title + " " + "─" * (44 - len(title)) + "┐", file=self.out, flush=True)
        print(f"  │ {label:<44} │", file=self.out, flush=True)
        print(f"  │ Current: {current_display:<35} │", file=self.out, flush=True)
        print("  └──────────────────────────────────────────────┘", file=self.out, flush=True)
        self.box_lines = _REBIND_BOX_LINES

    def update(self, binding: HotkeyBinding, hint: str | None = None) -> None:
        """Draw or refresh the Modifiers / Key overlay without scrolling."""
        line1 = f"  Modifiers: {binding.display_modifiers_field()}"
        line2 = f"  Key: {binding.display_key_field()}"
        line3 = hint or (
            "  Press modifiers to toggle, then one key. "
            "Backspace = undo, Enter = confirm, Esc = keep."
        )
        _transcript_line(
            "overlay "
            f"modifiers={binding.display_modifiers_field()!r} "
            f"key={binding.display_key_field()!r}"
        )
        if not self._overlay_drawn:
            print(line1, file=self.out, flush=True)
            print(line2, file=self.out, flush=True)
            print(line3, file=self.out, flush=True)
            self._overlay_drawn = True
            return
        print(
            f"\033[{_CAPTURE_OVERLAY_LINES}A\r\033[K{line1}\n\r\033[K{line2}\n\r\033[K{line3}",
            file=self.out,
            flush=True,
        )

    def clear(self) -> None:
        """Mark the overlay finished; the menu caller redraws with ``cm_clear``."""
        self._overlay_drawn = False
        self.box_lines = 0


def _transcript_line(line: str) -> None:
    """Append one capture transcript line when ISC_CAPTURE_TRANSCRIPT is set."""
    path = os.environ.get("ISC_CAPTURE_TRANSCRIPT")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    except OSError as error:
        LOGGER.debug("could not write capture transcript: %s", error)


def _read_tty_byte(stream: BinaryIO, parser: TtyInputParser) -> bytes:
    """Read one byte, flushing a lone Esc when no follow-up arrives."""
    from select import select

    if not stream.isatty():
        return stream.read(1)
    if parser._escaping and parser._buffer == b"\x1b":
        ready, _, _ = select([stream], [], [], 0.05)
        if not ready:
            return b""
    return stream.read(1)


def _tty_current_display(current: str, modifier_only: bool) -> str:
    """Render the current value shown in the rebind box header.

    Parameters: current - the stored value; modifier_only - True for modifier fields.
    Returns: the friendly display string, or the raw value when unparsable.
    """
    try:
        return display_accelerator(current) if not modifier_only else (
            "Ctrl" if current == "Control" else current
        )
    except ValueError:
        return current


def _tty_finish(overlay: CaptureOverlay, value: str | None) -> str | None:
    """Clear the overlay and produce the final capture result.

    Parameters: overlay - the active capture overlay; value - the confirmed value.
    Returns: ``value`` after marking the overlay finished.
    """
    overlay.clear()
    return value


def _tty_confirm(
    binding: HotkeyBinding, overlay: CaptureOverlay, modifier_only: bool
) -> str | None | bool:
    """Resolve an Enter press against the current binding state.

    Parameters: binding - the capture state; overlay - the active overlay;
        modifier_only - True when only a modifier may be captured.
    Returns: the confirmed value, ``None`` to keep the current value, or
        ``False`` when the binding is incomplete and the overlay redrew a hint.
    """
    if binding.is_empty():
        return _tty_finish(overlay, None)
    if modifier_only:
        modifiers = binding.modifiers
        if not modifiers:
            overlay.update(
                binding,
                hint="  ! Press one modifier, then Enter to confirm.",
            )
            return False
        return _tty_finish(overlay, modifiers[-1])
    if not binding.is_complete():
        overlay.update(
            binding,
            hint="  ! Press one key, then Enter to confirm.",
        )
        return False
    return _tty_finish(overlay, binding.to_accelerator())


def _tty_apply_actions(
    binding: HotkeyBinding,
    actions: list[TtyAction],
    overlay: CaptureOverlay,
    *,
    single_key: bool = False,
    modifier_only: bool = False,
) -> str | None | bool:
    """Apply decoded actions to the binding and classify the outcome.

    Parameters: binding - the capture state; actions - decoded TTY actions;
        overlay - the active overlay; single_key - capture one key only;
        modifier_only - capture one modifier only.
    Returns: a finished value (``str``/``None``), ``True`` when the overlay
        should redraw, or ``False`` when it redrew with an error hint.
    """
    redraw = False
    for action in actions:
        result = apply_tty_action(
            binding,
            action,
            single_key=single_key,
            modifier_only=modifier_only,
        )
        if result == "cancel":
            return _tty_finish(overlay, None)
        if result == "confirm":
            return _tty_confirm(binding, overlay, modifier_only)
        if result == "back":
            redraw = True
        if action.kind in {"mod", "sync_mods", "key"}:
            redraw = True
    return redraw


def capture_binding_tty(
    label: str,
    current: str,
    *,
    single_key: bool = False,
    modifier_only: bool = False,
    show_box: bool = False,
    stream: BinaryIO | None = None,
    out: TextIO = sys.stderr,
) -> str | None:
    """Capture one hotkey from raw terminal key presses.

    Modifier keys toggle on repeat press; simultaneous chord reports replace held
    modifiers via :meth:`HotkeyBinding.set_modifiers_from_chord`. Exactly one
    non-modifier key completes the binding (except ``modifier_only``). Returns
    the GTK accelerator (or canonical modifier name) on confirm, ``None`` when
    the user keeps the current value, and re-prompts when incomplete.
    """
    stream = stream or sys.stdin.buffer
    binding = HotkeyBinding()
    parser = TtyInputParser()
    overlay = CaptureOverlay(out)
    current_display = _tty_current_display(current, modifier_only)
    if show_box:
        overlay.draw_box(label, current_display, modifier=modifier_only)

    overlay.update(binding)

    with kitty_keyboard_protocol(out), raw_tty(stream):
        while True:
            chunk = _read_tty_byte(stream, parser)
            if not chunk:
                if parser._escaping and parser._buffer == b"\x1b":
                    for action in parser._flush_escape(cancel=True):
                        outcome = _tty_apply_actions(
                            binding,
                            [action],
                            overlay,
                            single_key=single_key,
                            modifier_only=modifier_only,
                        )
                        if outcome is None or isinstance(outcome, str):
                            return outcome
                        if outcome is True:
                            overlay.update(binding)
                if not stream.isatty():
                    return _tty_finish(overlay, None)
                continue
            for action in parser.feed(chunk):
                outcome = _tty_apply_actions(
                    binding,
                    [action],
                    overlay,
                    single_key=single_key,
                    modifier_only=modifier_only,
                )
                if outcome is None or isinstance(outcome, str):
                    return outcome
                if outcome is True:
                    overlay.update(binding)
