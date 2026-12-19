"""hotkey_binding.py - the press/back/format/accelerator state machine.

Owns :class:`HotkeyBinding` (accumulating modifiers plus a single key from
discrete presses) and :func:`token_for_evdev_key` (evdev name to binding
token). Pure logic, import-safe and unit-tested through ``hotkey_capture``.
"""

from __future__ import annotations

from hotkey_vocabulary import (
    EVDEV_MODIFIERS,
    EVDEV_MOUSE_BUTTONS,
    EVDEV_NAMED_KEYS,
    MODIFIER_DISPLAY,
    MODIFIER_ORDER,
    MOUSE_TRIGGER_EVENT,
)


class HotkeyBinding:
    """Accumulate modifiers and a single key from discrete key presses.

    The binding records an *ordered* history of presses so that
    :meth:`back` can undo exactly the most recent one. Modifier keys toggle on
    repeat press (left and right physical keys map to the same canonical name);
    only one non-modifier key is ever held (pressing a second key replaces the
    first, honoring the "many modifiers but only one key" rule).
    """

    def __init__(self, mouse_mode: bool = False) -> None:
        self.mouse_mode = mouse_mode
        # Ordered press history of (kind, name) where kind is "mod" or "key".
        self._events: list[tuple[str, str]] = []

    @property
    def modifiers(self) -> list[str]:
        """Return the accumulated modifiers in canonical emit order."""
        held = {name for kind, name in self._events if kind == "mod"}
        return [name for name in MODIFIER_ORDER if name in held]

    @property
    def key(self) -> str | None:
        """Return the current non-modifier key, or ``None`` when unset."""
        keys = [name for kind, name in self._events if kind == "key"]
        return keys[-1] if keys else None

    def is_empty(self) -> bool:
        """Return True when nothing has been captured yet."""
        return not self._events

    def is_complete(self) -> bool:
        """Return True when a key has been captured (a bindable hotkey)."""
        return self.key is not None

    def toggle_modifier(self, name: str) -> str:
        """Toggle a modifier on or off when its physical key is pressed again.

        Args:
            name: A canonical modifier name (``Control``/``Alt``/``Super``/``Shift``).

        Returns:
            ``"added"`` when newly held, ``"removed"`` when toggled off.
        """
        if name not in MODIFIER_ORDER:
            raise ValueError(f"unknown modifier {name!r}")
        if any(kind == "mod" and held == name for kind, held in self._events):
            for index in range(len(self._events) - 1, -1, -1):
                kind, held = self._events[index]
                if kind == "mod" and held == name:
                    del self._events[index]
                    return "removed"
        self._events.append(("mod", name))
        return "added"

    def ensure_modifier(self, name: str) -> str:
        """Add a modifier when bundled with a key chord without toggling off.

        Args:
            name: A canonical modifier name.

        Returns:
            ``"added"`` when newly recorded, ``"duplicate"`` when already held.
        """
        if name not in MODIFIER_ORDER:
            raise ValueError(f"unknown modifier {name!r}")
        if any(kind == "mod" and held == name for kind, held in self._events):
            return "duplicate"
        self._events.append(("mod", name))
        return "added"

    def set_modifiers_from_chord(self, names: list[str]) -> None:
        """Replace toggled modifiers with those held during a simultaneous chord.

        Stale modifiers tapped earlier are cleared so a chord report reflects
        only the modifiers physically held with that key press.
        """
        held = {name for name in names if name in MODIFIER_ORDER}
        self._events = [event for event in self._events if event[0] != "mod"]
        for name in MODIFIER_ORDER:
            if name in held:
                self._events.append(("mod", name))

    def add_modifier(self, name: str) -> str:
        """Backward-compatible alias for :meth:`toggle_modifier`."""
        return self.toggle_modifier(name)

    def set_key(self, name: str) -> str:
        """Set the single key, replacing any previous key.

        Args:
            name: The key spelling (a letter, named key, or mouse trigger token).

        Returns:
            ``"added"`` when no key was held before, otherwise ``"replaced"``.
        """
        had_key = self.key is not None
        self._events = [event for event in self._events if event[0] != "key"]
        self._events.append(("key", name))
        return "replaced" if had_key else "added"

    def toggle_key(self, name: str) -> str:
        """Toggle the single key off when the same key is pressed again.

        Args:
            name: The key spelling (a letter, named key, or mouse trigger token).

        Returns:
            ``"added"``, ``"replaced"``, or ``"removed"`` when toggled off.
        """
        if self.key == name:
            self._events = [event for event in self._events if event[0] != "key"]
            return "removed"
        return self.set_key(name)

    def back(self) -> tuple[str, str] | None:
        """Remove and return the most recent press, or ``None`` when empty."""
        if not self._events:
            return None
        return self._events.pop()

    def clear(self) -> None:
        """Discard all captured input."""
        self._events = []

    def display_modifiers_field(self) -> str:
        """Render active modifiers for the capture overlay (``Ctrl+Shift``)."""
        parts = [MODIFIER_DISPLAY[name] for name in self.modifiers]
        return "+".join(parts) if parts else "(none)"

    def display_key_field(self) -> str:
        """Render the captured non-modifier key for the capture overlay."""
        if self.key is None:
            return "(none)"
        key = self.key
        return key.upper() if len(key) == 1 else key

    def display(self) -> str:
        """Render the live ``Ctrl+Super+S`` style preview.

        Modifiers are shown in canonical order using their short names and the
        key (if any) is upper-cased for single letters. An empty binding renders
        as ``(none)``.
        """
        parts = [MODIFIER_DISPLAY[name] for name in self.modifiers]
        if self.key is not None:
            parts.append(self.display_key_field())
        return "+".join(parts) if parts else "(none)"

    def to_accelerator(self) -> str:
        """Return the canonical GTK accelerator (``<Super><Shift>s``).

        Raises:
            ValueError: When no key is set, or in ``mouse_mode`` where the key is
                a pointer button that has no GTK accelerator representation.
        """
        if self.key is None:
            raise ValueError("no key captured")
        if self.key in MOUSE_TRIGGER_EVENT:
            raise ValueError(f"mouse trigger {self.key!r} has no GTK accelerator")
        prefix = "".join(f"<{name}>" for name in self.modifiers)
        return f"{prefix}{self.key}"

    def to_trigger(self) -> tuple[list[str], str]:
        """Return ``(modifiers, event_name)`` for a pointer-driven trigger.

        Used by the window-placement tiling service, whose "hotkey" is a set of
        held modifiers plus a mouse Back/Forward button rather than a GTK
        accelerator.

        Raises:
            ValueError: When the captured key is not a mouse trigger token.
        """
        if self.key not in MOUSE_TRIGGER_EVENT:
            raise ValueError(f"{self.key!r} is not a mouse trigger")
        return self.modifiers, MOUSE_TRIGGER_EVENT[self.key]


def token_for_evdev_key(name: str, mouse_mode: bool = False) -> tuple[str, str] | None:
    """Map an evdev key/button name to a ``(kind, value)`` binding token.

    Args:
        name: An evdev name such as ``KEY_LEFTCTRL``, ``KEY_S`` or ``BTN_BACK``.
        mouse_mode: When True, side buttons and the ``F``/``B`` stand-ins map to
            mouse trigger tokens; otherwise ``F``/``B`` are ordinary letters.

    Returns:
        ``("mod", canonical)`` for a modifier, ``("key", spelling)`` for a key or
        mouse trigger, or ``None`` when the name is not bindable.
    """
    if name in EVDEV_MODIFIERS:
        return ("mod", EVDEV_MODIFIERS[name])
    if mouse_mode and name in EVDEV_MOUSE_BUTTONS:
        return ("key", EVDEV_MOUSE_BUTTONS[name])
    if not mouse_mode and name in EVDEV_NAMED_KEYS:
        return ("key", EVDEV_NAMED_KEYS[name])
    if name in EVDEV_NAMED_KEYS:
        return ("key", EVDEV_NAMED_KEYS[name])
    if name.startswith("KEY_"):
        raw = name[len("KEY_"):]
        if len(raw) == 1 and raw.isalnum():
            return ("key", raw.lower())
    return None
