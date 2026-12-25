"""hotkey_cli.py - command-line entrypoint for the hotkey capture engine.

Owns the CLI surface used by ``hotkey_capture.sh``: one outer parser
(:func:`build_parser`) plus a thin per-command dispatch in :func:`main`. Each
command handler is a small operation that prints its functional result on
stdout and diagnostics on stderr; the interactive drivers live in
``hotkey_tty.py`` / ``hotkey_evdev.py``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from logging_utils import get_logger, log_call

from hotkey_accelerator import (
    _read_conflict_candidates,
    add_modifier_to_accelerator,
    display_accelerator,
    normalize_modifier,
    to_gnome_accelerator,
)
from hotkey_config import _read_config_value, _set_config_value
from hotkey_evdev import capture_binding
from hotkey_tty import capture_binding_tty

LOGGER = get_logger("hotkey_capture", "hotkey_capture.log")

def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subcommand per CLI operation.

    Parameters: none.
    Returns: the configured ArgumentParser with the ``command`` selector.
    """
    parser = argparse.ArgumentParser(description="Interactive hotkey capture")
    sub = parser.add_subparsers(dest="command", required=True)

    accel = sub.add_parser("accel", help="Convert friendly spec to GTK accelerator")
    accel.add_argument("spec")

    display = sub.add_parser("display", help="Render a friendly accelerator value")
    display.add_argument("spec")

    modifier = sub.add_parser("modifier", help="Validate exactly one modifier")
    modifier.add_argument("spec")

    add_modifier = sub.add_parser("add-modifier", help="Add a modifier to an accelerator")
    add_modifier.add_argument("accelerator")
    add_modifier.add_argument("modifier")

    config_get = sub.add_parser("config-get", help="Read one persisted field")
    config_get.add_argument("path")
    config_get.add_argument("key")
    config_get.add_argument("default", nargs="?", default="")

    config_set = sub.add_parser("config-set", help="Persist one validated field")
    config_set.add_argument("path")
    config_set.add_argument("key")
    config_set.add_argument("value")

    cap = sub.add_parser("capture", help="Interactively capture a hotkey")
    cap.add_argument("--label", required=True)
    cap.add_argument("--default", required=True)
    cap.add_argument("--single-key", action="store_true")
    cap.add_argument("--mouse", action="store_true")

    prompt = sub.add_parser(
        "prompt-capture",
        help="Press-to-capture one field value for component-menu rebind",
    )
    prompt.add_argument("--label", required=True)
    prompt.add_argument("--current", required=True)
    prompt.add_argument("--single-key", action="store_true")
    prompt.add_argument("--modifier-only", action="store_true")
    prompt.add_argument(
        "--show-box",
        action="store_true",
        help="Draw the bordered rebind header and erase it on exit",
    )
    return parser

def _run_accel(args: argparse.Namespace) -> int:
    """Convert a friendly spec to a GTK accelerator on stdout.

    Parameters: args - parsed ``accel`` command namespace.
    Returns: zero after printing, two on an invalid spec.
    """
    try:
        print(to_gnome_accelerator(args.spec))
    except ValueError as error:
        print(f"Invalid hotkey: {error}", file=sys.stderr)
        return 2
    return 0

def _run_display(args: argparse.Namespace) -> int:
    """Render a friendly accelerator value on stdout.

    Parameters: args - parsed ``display`` command namespace.
    Returns: zero after printing, two on an invalid spec.
    """
    try:
        print(display_accelerator(args.spec))
    except ValueError as error:
        print(f"Invalid hotkey: {error}", file=sys.stderr)
        return 2
    return 0

def _run_modifier(args: argparse.Namespace) -> int:
    """Validate exactly one modifier and print its canonical name.

    Parameters: args - parsed ``modifier`` command namespace.
    Returns: zero after printing, two on an invalid modifier.
    """
    try:
        print(normalize_modifier(args.spec))
    except ValueError as error:
        print(f"Invalid modifier: {error}", file=sys.stderr)
        return 2
    return 0

def _run_add_modifier(args: argparse.Namespace) -> int:
    """Add one modifier to an accelerator and print the combined result.

    Parameters: args - parsed ``add-modifier`` command namespace.
    Returns: zero after printing, two on an invalid accelerator or modifier.
    """
    try:
        print(add_modifier_to_accelerator(args.accelerator, args.modifier))
    except ValueError as error:
        print(f"Invalid modifier: {error}", file=sys.stderr)
        return 2
    return 0

def _run_config_get(args: argparse.Namespace) -> int:
    """Read one persisted field and print its value on stdout.

    Parameters: args - parsed ``config-get`` command namespace.
    Returns: zero after printing the stored or default value.
    """
    print(_read_config_value(Path(args.path), args.key, args.default))
    return 0

def _run_config_set(args: argparse.Namespace) -> int:
    """Persist one validated field.

    Parameters: args - parsed ``config-set`` command namespace.
    Returns: zero on success, two when the value could not be saved.
    """
    try:
        _set_config_value(Path(args.path), args.key, args.value)
    except (OSError, ValueError) as error:
        print(f"Could not save field: {error}", file=sys.stderr)
        return 2
    return 0

def _run_capture(args: argparse.Namespace) -> int:
    """Interactively capture a hotkey with the evdev driver.

    Parameters: args - parsed ``capture`` command namespace.
    Returns: zero after printing the chosen accelerator or the default.
    """
    conflicts = []
    if not sys.stdin.isatty():
        conflicts = _read_conflict_candidates(sys.stdin)
    chosen = capture_binding(
        args.label,
        args.default,
        single_key=args.single_key,
        mouse_mode=args.mouse,
        conflicts=conflicts,
    )
    if chosen is None:
        chosen = args.default
    print(chosen)
    return 0

def _run_prompt_capture(args: argparse.Namespace) -> int:
    """Press-to-capture one field value with the raw-TTY driver.

    Parameters: args - parsed ``prompt-capture`` command namespace.
    Returns: zero; prints the captured value on stdout when one was chosen.
    """
    chosen = capture_binding_tty(
        args.label,
        args.current,
        single_key=args.single_key,
        modifier_only=args.modifier_only,
        show_box=args.show_box,
    )
    if chosen is not None:
        print(chosen)
    return 0

_COMMANDS = {
    "accel": _run_accel,
    "display": _run_display,
    "modifier": _run_modifier,
    "add-modifier": _run_add_modifier,
    "config-get": _run_config_get,
    "config-set": _run_config_set,
    "capture": _run_capture,
    "prompt-capture": _run_prompt_capture,
}

@log_call(LOGGER)
def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint used by hotkey_capture.sh."""
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    handler = _COMMANDS.get(args.command)
    if handler is None:
        return 2
    result = handler(args)
    return result
