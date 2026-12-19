"""hotkey_accelerator.py - friendly<->GTK accelerator conversion and conflicts.

Owns the accelerator text conversions (``to_gnome_accelerator``,
``normalize_accelerator``, ``display_accelerator``, ``normalize_modifier``,
``add_modifier_to_accelerator``) and the GNOME default collision reporting
(``find_conflicts`` / ``describe_conflicts`` / ``_read_conflict_candidates``).
"""

from __future__ import annotations

import re
from typing import Iterable

from logging_utils import get_logger, log_call

from hotkey_vocabulary import MODIFIER_ALIASES, MODIFIER_DISPLAY, MODIFIER_ORDER

LOGGER = get_logger("hotkey_capture", "hotkey_capture.log")


@log_call(LOGGER)
def to_gnome_accelerator(spec: str) -> str:
    """Convert a friendly ``modifier+key`` spec to a GTK accelerator string.

    The final ``+``-separated token is the key; every preceding token must be a
    recognized modifier. Modifiers are de-duplicated and emitted in canonical
    order; the key token is preserved verbatim.

    Raises:
        ValueError: When the spec is empty, malformed, or names an unknown
            modifier.
    """
    raw = (spec or "").strip()
    if not raw:
        raise ValueError("empty hotkey specification")
    tokens = [part.strip() for part in raw.split("+")]
    if any(not token for token in tokens):
        raise ValueError(f"malformed hotkey {spec!r}: empty modifier or key")
    *modifier_tokens, key = tokens
    if not key:
        raise ValueError(f"hotkey {spec!r} has no key")
    seen: set[str] = set()
    for token in modifier_tokens:
        canonical = MODIFIER_ALIASES.get(token.lower())
        if canonical is None:
            raise ValueError(f"unknown modifier {token!r} in hotkey {spec!r}")
        seen.add(canonical)
    prefix = "".join(f"<{name}>" for name in MODIFIER_ORDER if name in seen)
    return f"{prefix}{key}"


_GTK_MODIFIER_RE = re.compile(r"<([^>]+)>")


def normalize_accelerator(text: str) -> tuple[frozenset[str], str]:
    """Reduce a friendly or GTK accelerator to a comparable (modifiers, key).

    Makes ``<Super><Alt>e`` and ``alt+super+E`` compare equal so conflict
    detection is order- and case-insensitive.

    Raises:
        ValueError: When the spec is empty, has no key, or names an unknown
            modifier.
    """
    value = (text or "").strip()
    if not value:
        raise ValueError("empty accelerator")
    modifiers: set[str] = set()
    if "<" in value:
        for token in _GTK_MODIFIER_RE.findall(value):
            canonical = MODIFIER_ALIASES.get(token.lower())
            if canonical is None:
                raise ValueError(f"unknown modifier {token!r} in accelerator {text!r}")
            modifiers.add(canonical)
        key = _GTK_MODIFIER_RE.sub("", value)
    else:
        parts = [part.strip() for part in value.split("+") if part.strip()]
        if not parts:
            raise ValueError(f"accelerator {text!r} has no key")
        *modifier_tokens, key = parts
        for token in modifier_tokens:
            canonical = MODIFIER_ALIASES.get(token.lower())
            if canonical is None:
                raise ValueError(f"unknown modifier {token!r} in accelerator {text!r}")
            modifiers.add(canonical)
    if not key:
        raise ValueError(f"accelerator {text!r} has no key")
    return frozenset(modifiers), key.lower()


def display_accelerator(text: str) -> str:
    """Render a friendly ``Ctrl+Super+W`` value from GTK or typed syntax."""
    modifiers, key = normalize_accelerator(text)
    parts = [MODIFIER_DISPLAY[name] for name in MODIFIER_ORDER if name in modifiers]
    parts.append(key.upper() if len(key) == 1 else key)
    return "+".join(parts)


def normalize_modifier(text: str) -> str:
    """Return one canonical modifier, rejecting chords and non-modifier keys."""
    raw = (text or "").strip()
    if not raw or "+" in raw or "<" in raw or ">" in raw:
        raise ValueError("enter exactly one modifier: Shift, Ctrl, Alt, or Super")
    modifier = MODIFIER_ALIASES.get(raw.lower())
    if modifier is None:
        raise ValueError(f"unknown modifier {text!r}")
    return modifier


def add_modifier_to_accelerator(accelerator: str, modifier: str) -> str:
    """Add one modifier to an accelerator without allowing a no-op collision."""
    modifiers, key = normalize_accelerator(accelerator)
    canonical = normalize_modifier(modifier)
    if canonical in modifiers:
        raise ValueError(
            f"{MODIFIER_DISPLAY[canonical]} is already part of {display_accelerator(accelerator)}"
        )
    combined = set(modifiers)
    combined.add(canonical)
    prefix = "".join(f"<{name}>" for name in MODIFIER_ORDER if name in combined)
    return f"{prefix}{key}"


def find_conflicts(
    accelerator: str, candidates: Iterable[tuple[str, str]]
) -> list[tuple[str, str]]:
    """Return the ``(identifier, stored)`` candidates that shadow ``accelerator``.

    Args:
        accelerator: A friendly or GTK accelerator the user is assigning.
        candidates: Iterable of ``(identifier, stored_accelerator)`` pairs, e.g.
            ``("org.gnome.shell.keybindings show-screenshot-ui", "<Shift><Super>s")``.

    Returns:
        The candidate pairs whose stored accelerator matches, unparsable stored
        values skipped.
    """
    try:
        target = normalize_accelerator(accelerator)
    except ValueError:
        return []
    matches: list[tuple[str, str]] = []
    for identifier, stored in candidates:
        try:
            if normalize_accelerator(stored) == target:
                matches.append((identifier, stored))
        except ValueError:
            continue
    return matches


def describe_conflicts(conflicts: list[tuple[str, str]]) -> list[str]:
    """Render human-readable "will be unbound" lines for a conflict list."""
    return [
        f"{identifier}  (currently {stored}) will be unbound"
        for identifier, stored in conflicts
    ]


def _read_conflict_candidates(stream) -> list[tuple[str, str]]:
    """Parse ``identifier<TAB>accelerator`` lines into candidate pairs."""
    candidates: list[tuple[str, str]] = []
    for line in stream:
        line = line.rstrip("\n")
        if not line.strip():
            continue
        identifier, tab, accel = line.partition("\t")
        if not tab:
            continue
        candidates.append((identifier.strip(), accel.strip()))
    return candidates
