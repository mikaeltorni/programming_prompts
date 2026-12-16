---
name: srp
description: >-
  v0.0.89 — Keep modules and functions focused as they grow. Parse raw input
  once, call validators from operations and share equivalent decisions.
---

# Single responsibility from the first edit

Before writing, locate the existing owner and its callers. For each file you
expect to grow, identify what changes together. Inspect the surrounding
functions and sibling modules even when the insertion point is obvious.

Treat a file around 500 lines, a function around 80 lines, or a second
independent responsibility at any size as a signal to review the boundary.
Consider projected size for new work too. These are review cues, never quotas.
Distinguish inherited size from added behavior. Edit the maintained source of
generated or shared copies.

Keep a cohesive fix local. When adding an independent concern to a large file,
use its existing module or put the new behavior in a focused sibling from the
first draft. For example, a UI callback can collect input, call a decision
function and render its result. Keep persistence and process execution behind
their own interfaces. Pass only needed values, keep state with one owner and
preserve public imports, packaging and installed entrypoints. A typed callback
with no raw input needs no parser. In a long function, look for a step with
a clear input and result. Extract it when it changes independently. Keep the sequence
visible in the caller and avoid passing the entire controller to the helper.

Review the largest changed functions and files against their starting versions.
Trace each new path to the owner actually called. Move mixed work and its
directly related helpers together, remove superseded paths and leave unrelated
legacy code alone. Avoid numbered file chunks, catch-all utilities, pass-through
layers and compressed code. If a reviewed file stays large, briefly explain
which responsibility holds the changed code together.

## Parsing, validation, operations and dispatch

Before the first application write, identify the current parser, operation and
applicable validators, then save that layout directly. Even one command with
zero operands needs a parsing boundary and a separately called operation when
it calculates or mutates. A minimal working inline entrypoint followed by later
extraction fails this rule, including in repairs. Preserve the public signature;
extract a supplied mixed entrypoint's parsing and operation in its first repair.

| Owner | Responsibility |
| --- | --- |
| Parser | Raw syntax, normalization, operand shape and token conversion; no acceptance checks on converted numbers. |
| Domain validators | Every requested value/resource acceptance predicate and rejection, including empty-state checks; operations call this owner from its first use, even with one caller. |
| Operations | Separate callables that call applicable validators, calculate results and change state. |
| Public dispatch | Parse once, route converted arguments unchanged, return/format results. |

Apply only the request's current acceptance rules. After conversion, sign,
finiteness and integrality checks belong in validators called by operations.
Never repeat them in parsing, even when the operation already calls a validator.

Implement only the current capability. Future commands/selectors wait for their
own cycle. A validator called by one current operation owns a current rule; it
is not speculative scaffolding. Do not invent domain restrictions.

## Parse completely before routing

One outer parser receives raw input and returns the selector and fully converted
arguments. It owns strip/split/slicing/regex/text normalization, selector
classification, operand counts before indexing and conversion. Validate every
current form, including zero-operand forms; exact matching is valid. Smaller form
parsers may compose inside this boundary, including receiving raw text there.
Dispatch calls only the outer parser, never selects a form parser from raw input.

Prefer `(selector, arguments)` from the first slice. Arguments-only parsing is
valid for one operation; a validated selector suffices for a zero-operand form.
When adding forms, update that return and its caller together. Return normalized
text and numeric values, never numeric strings or unchecked operand lists.

Builtin conversion errors and lexical numeric grammar belong to parsing.
After `float()` or `Decimal()` succeeds, rejection through `math.isfinite()`,
`value.is_finite()` or `value.is_integer()` belongs to a called domain validator,
including the first whole-number capability. Raising a conversion exception
after one of these predicates still rejects a converted value; it does not make
the rule lexical. NaN and infinity can convert successfully. Magnitude,
zero-divisor and resource acceptance likewise belong to called validators.
Builtin `int(token)` rejecting lexical syntax stays in parsing. Representation
normalization is permitted only when it preserves acceptance and mathematical value.

## Operations call rule owners

Create and call a validator when a current operation first needs an acceptance
rule, including one used only in a conditional branch. The operation chooses
whether a rule applies; the validator owns its predicate and rejection. Validate
before calculating/mutating. Operations receive converted arguments; they never
call token-conversion helpers.

This includes index bounds, resource relationships and conditional capacity checks.
Cover error returns and failed lookups too. A classifier calls its validator
before selecting a category. Move a rejecting fallback into that validator.
An inline `if ...: raise` in an operation still needs its called validator, even
with one caller. The operation may select a mode, then call the validator.

For example, a current command accepting finite whole-valued input can use:

```python
import math


def parse_command(command):
    """Parse the current half command into a selector and converted argument.
    Parameters: command - raw command text.
    Returns: the selector and converted numeric argument tuple.
    """
    print(f"command={command}")
    parts = command.strip().split()
    if len(parts) != 2 or parts[0] != "half":
        raise ValueError("invalid command shape")
    result = ("half", (float(parts[1]),))
    print(result)
    return result


def require_finite(value):
    """Accept the finite value required by the current operation.
    Parameters: value - already converted number.
    Returns: the accepted finite number.
    """
    print(f"value={value}")
    if not math.isfinite(value):
        raise ValueError("nonfinite value")
    print(value)
    return value


def require_integral(value):
    """Accept a finite whole-valued number.
    Parameters: value - already converted number.
    Returns: the accepted finite whole-valued number.
    """
    print(f"value={value}")
    value = require_finite(value)
    if not value.is_integer():
        raise ValueError("fractional value")
    print(value)
    return value


def calculate_half(value):
    """Calculate half an accepted whole-valued number.
    Parameters: value - already converted number.
    Returns: half the accepted value.
    """
    print(f"value={value}")
    value = require_integral(value)
    result = value / 2
    print(result)
    return result


def run_command(command):
    """Parse and route the current half command.
    Parameters: command - raw command text.
    Returns: the operation's numeric result.
    """
    print(f"command={command}")
    selector, arguments = parse_command(command)
    result = calculate_half(*arguments)
    print(result)
    return result
```

Apply the same boundary to Decimal. Widening acceptance changes the validator
and any necessary parser representation together: drop integrality when fractions
become accepted; retain finiteness only if the current contract requires it.

Before adding another operation, read related saved owners and report their
rules and current callers. Derive the new operation's prerequisites from its
contract; sharing storage or operand counts does not inherit another operation's
acceptance rules. Returning a value does not make a mutation a read-only query.
Reuse the same called validator when both operations require equivalent rules;
extract every earlier inline copy in that edit, including conditional guards and
shared subconditions. Positive-and-finite remains shared when another operation
also requires integrality. Different resource identities, names, units, error
messages, comparison direction or read/write callers do not make equivalent
acceptance different. Validate
each resource in a multi-resource operation. An unused helper shares nothing.

For an availability rule, both operations call `require_available(available, requested)`:

```python
def require_available(available, requested):
    """Accept a request within the currently available quantity.
    Parameters: available - quantity the resource can supply; requested - quantity to consume.
    Returns: the accepted requested quantity.
    """
    print(f"available={available}, requested={requested}")
    if requested > available:
        raise ValueError("insufficient available quantity")
    print(requested)
    return requested
```

An operation applying that rule conditionally calls it inside the applicable mode
branch. Extract its earlier inline comparison too when another operation needs it.

Share equivalent classifications/calculations too. A new response form calls the
existing operation helper rather than copying its branches; different output
strings do not make the calculation different. Sharing only its validator leaves
copied classification unshared. Distinct calculations/rules need no common helper;
opposing updates sharing storage are distinct operations.

## Keep dispatch thin and review the saved source

Dispatch may branch on the parsed selector, including a fallback, but never
repeat shape checks, convert tokens, reconstruct commands or inspect raw input
after parsing. Forward converted values unchanged. Operations own arithmetic,
deltas, sums/extrema/sorting/index adjustments, replacement/clearing and mutations.
An operation helper is a separate callable. A selector branch inside the public
entrypoint remains dispatch; zero operands do not permit arithmetic there.
For a one-based position, dispatch calls `operation(parsed_index)` unchanged;
the operation validates it and computes `parsed_index - 1`. Computing that offset
in dispatch or hiding it inside a helper argument is still operation logic.
For a shared operation, pass the parsed selector through. The operation chooses
the direction or mode. A read-only query with a domain rule still calls its
validator inside the query operation. Keep converted numbers numeric until
the operation returns.
Dispatch may read/format existing state directly, add a response label, keep a
universal representation guard, or format parsed text with an operation's already
computed result. No getter or formatting-only wrapper is required. A calculation
or domain classification hidden in formatting still belongs in an operation.

Before saving a working revision, trace every rejection to its parser or
validator, including error returns. Write dispatch last so it calls those
operations from the start.

Before each capability's final cumulative run, reopen the saved parser, dispatch,
validators and related operations, including unchanged earlier bodies. Report the
parser's converted return shape, dispatch arguments, and shared owners with all
current callers. Follow actual calls; compare every remaining inline acceptance
predicate and corresponding input role, including shared subconditions. Remove
obsolete parsing paths/branches, post-routing conversion and duplicated rules now;
passing behavior or helper names do not establish SRP. Keep growth focused, with
no parallel parsers or unrelated rewrites. Apply selected function documentation
and each function's own parameter/normal-return prints throughout.
