"""hotkey_evdev.py - best-effort evdev press-to-capture driver.

Owns :func:`capture_binding`, the interactive evdev reader used when a real
input device can be grabbed, plus its device discovery/grab/event-loop helpers.
It degrades to the caller's default when no input device can be read (for
example a non-interactive install); the pure state machine lives in
``hotkey_binding.py``.
"""

from __future__ import annotations

import sys

from logging_utils import get_logger

from hotkey_accelerator import describe_conflicts, find_conflicts
from hotkey_binding import HotkeyBinding, token_for_evdev_key
from hotkey_vocabulary import (
    EVDEV_BACK_KEYS,
    EVDEV_CANCEL_KEYS,
    EVDEV_CONFIRM_KEYS,
)

LOGGER = get_logger("hotkey_capture", "hotkey_capture.log")


def _open_input_devices():
    """Yield readable evdev InputDevices that emit keys or buttons.

    Returns an empty list when evdev is unavailable or nothing can be opened, so
    the caller falls back to the default without raising.
    """
    try:
        from evdev import InputDevice, ecodes, list_devices
    except Exception as error:  # pragma: no cover - environment dependent
        LOGGER.warning("evdev unavailable: %s", error)
        return []
    devices = []
    for path in list_devices():
        try:
            dev = InputDevice(path)
        except OSError:
            continue
        caps = dev.capabilities(absinfo=False)
        if ecodes.EV_KEY in caps:
            devices.append(dev)
        else:
            dev.close()
    return devices


def _capture_print_intro(
    label: str, default: str, *, single_key: bool, mouse_mode: bool, out
) -> None:
    """Print the capture prompt header lines.

    Parameters: label - human description of the hotkey; default - kept value;
        single_key - capture one key only; mouse_mode - capture a pointer
        trigger; out - prompt stream.
    Returns: None after printing the instructions.
    """
    print(
        f"\nPress keys for '{label}'. Modifiers accumulate; "
        f"{'one key' if single_key else 'one key + any modifiers'}.",
        file=out,
    )
    if mouse_mode:
        print(
            "  Mouse Back/Forward = the trigger button. No side buttons? "
            "Press keyboard B (=Back) or F (=Forward).",
            file=out,
        )
    print(
        f"  Backspace = remove last, Enter = confirm, Esc = keep default [{default}].",
        file=out,
    )


def _capture_render(
    binding: HotkeyBinding,
    label: str,
    *,
    mouse_mode: bool,
    conflicts: list[tuple[str, str]],
    out,
) -> None:
    """Redraw the live ``+``-joined preview and real-time conflict warnings.

    Parameters: binding - the capture state; label - prompt label; mouse_mode -
        pointer trigger capture; conflicts - candidates to warn about; out -
        prompt stream.
    Returns: None after redrawing the single prompt line.
    """
    preview = binding.display()
    print(f"\r\033[K  {label}: {preview}", end="", file=out, flush=True)
    if binding.is_complete() and not mouse_mode:
        try:
            accel = binding.to_accelerator()
            hits = find_conflicts(accel, conflicts)
            for line in describe_conflicts(hits):
                print(f"\n    ! {line}", end="", file=out, flush=True)
        except ValueError:
            pass


def _capture_grab_devices(devices) -> None:
    """Grab every readable device so key presses reach the installer only.

    Parameters: devices - opened evdev InputDevice list.
    Returns: None; devices that cannot be grabbed are skipped.
    """
    for dev in devices:
        try:
            dev.grab()
        except OSError:
            LOGGER.debug("could not grab %s", getattr(dev, "path", "?"))


def _capture_release_devices(devices, *, out) -> None:
    """Ungrab, close and quiet every device after capture.

    Parameters: devices - opened evdev InputDevice list; out - prompt stream.
    Returns: None after releasing the devices and printing a newline.
    """
    for dev in devices:
        try:
            dev.ungrab()
        except OSError:
            pass
        dev.close()
    print("", file=out)


def _capture_apply_key(
    binding: HotkeyBinding, keyname: str, *, single_key: bool, mouse_mode: bool
) -> str:
    """Fold one evdev key-down event into the binding.

    Parameters: binding - the capture state; keyname - the evdev key name;
        single_key - capture one key only; mouse_mode - pointer trigger capture.
    Returns: one of ``confirm``, ``cancel``, ``back``, ``input`` or ``ignore``.
    """
    if keyname in EVDEV_CONFIRM_KEYS:
        return "confirm" if binding.is_complete() else "ignore"
    if keyname in EVDEV_CANCEL_KEYS:
        return "cancel"
    if keyname in EVDEV_BACK_KEYS:
        binding.back()
        return "back"
    token = token_for_evdev_key(keyname, mouse_mode=mouse_mode)
    if token is None:
        return "ignore"
    kind, value = token
    if single_key:
        if kind == "key":
            binding.clear()
            binding.set_key(value)
    elif kind == "mod":
        binding.toggle_modifier(value)
    else:
        binding.toggle_key(value)
    return "input"


def _capture_event_loop(
    devices,
    binding: HotkeyBinding,
    label: str,
    *,
    default: str,
    single_key: bool,
    mouse_mode: bool,
    conflicts: list[tuple[str, str]],
    out,
) -> str:
    """Read device events until confirm/cancel or the idle timeout.

    Parameters: devices - grabbed evdev devices; binding - the capture state;
        label - prompt label; default - value kept on cancel/idle; single_key -
        capture one key only; mouse_mode - pointer trigger capture; conflicts -
        candidates to warn about; out - prompt stream.
    Returns: the confirmed accelerator/trigger, or ``default`` on cancel/idle.
    """
    from select import select

    import time

    from evdev import categorize, ecodes

    result: str | None = default
    idle_timeout = 120.0  # never block the installer forever; keep default if idle
    last_activity = time.monotonic()
    active = True
    while active:
        ready, _, _ = select(devices, [], [], 1.0)
        if not ready:
            if time.monotonic() - last_activity > idle_timeout:
                print("\n  (no input — keeping default)", file=out)
                result = default
                break
            continue
        last_activity = time.monotonic()
        for dev in ready:
            try:
                events = list(dev.read())
            except OSError:
                continue
            for event in events:
                if event.type != ecodes.EV_KEY or event.value != 1:
                    continue  # key-down only
                keyname = _event_keyname(categorize(event))
                outcome = _capture_apply_key(
                    binding, keyname, single_key=single_key, mouse_mode=mouse_mode
                )
                if outcome == "confirm":
                    result = _finalize(binding, mouse_mode)
                    active = False
                    break
                if outcome == "cancel":
                    result = default
                    active = False
                    break
                if outcome in {"back", "input"}:
                    _capture_render(
                        binding,
                        label,
                        mouse_mode=mouse_mode,
                        conflicts=conflicts,
                        out=out,
                    )
            if not active:
                break
    return result


def capture_binding(
    label: str,
    default: str,
    *,
    single_key: bool = False,
    mouse_mode: bool = False,
    conflicts: list[tuple[str, str]] | None = None,
    out=sys.stderr,
) -> str | None:
    """Interactively capture one hotkey by reading key presses from evdev.

    Prints a live ``+``-joined preview and real-time conflict warnings to
    ``out``. Returns the chosen GTK accelerator (or ``modifiers|EVENT`` for a
    mouse trigger) on confirm, the ``default`` on cancel, or ``None`` when no
    input device is readable (the caller then keeps its default).

    Args:
        label: Human description shown in the prompt.
        default: The accelerator kept when the user cancels or capture is
            unavailable.
        single_key: When True, only one key and no modifiers are captured
            (used for the single-key screenshot binding).
        mouse_mode: Capture a pointer Back/Forward trigger instead of a key.
        conflicts: ``(identifier, stored)`` candidates to warn about live.
        out: Stream for the interactive prompt (defaults to stderr).
    """
    try:
        from evdev import categorize, ecodes  # noqa: F401
    except Exception as error:  # pragma: no cover
        LOGGER.warning("evdev unavailable, keeping default: %s", error)
        return None

    devices = _open_input_devices()
    if not devices:
        print("  (no readable input device — keeping default)", file=out)
        return None

    conflicts = conflicts or []
    binding = HotkeyBinding(mouse_mode=mouse_mode)

    _capture_print_intro(
        label, default, single_key=single_key, mouse_mode=mouse_mode, out=out
    )
    _capture_render(
        binding, label, mouse_mode=mouse_mode, conflicts=conflicts, out=out
    )
    _capture_grab_devices(devices)
    try:
        result = _capture_event_loop(
            devices,
            binding,
            label,
            default=default,
            single_key=single_key,
            mouse_mode=mouse_mode,
            conflicts=conflicts,
            out=out,
        )
    finally:
        _capture_release_devices(devices, out=out)
    return result


def _event_keyname(categorized) -> str:
    """Return a single evdev key name from a categorized key event."""
    keycode = getattr(categorized, "keycode", "")
    if isinstance(keycode, (list, tuple)):
        return keycode[0] if keycode else ""
    return keycode


def _finalize(binding: HotkeyBinding, mouse_mode: bool) -> str:
    """Serialize a completed binding to the string the shell consumes."""
    if mouse_mode:
        modifiers, event = binding.to_trigger()
        return f"{'+'.join(modifiers)}|{event}"
    return binding.to_accelerator()
