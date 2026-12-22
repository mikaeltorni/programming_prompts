---
name: srp
description: >-
  v0.0.94 — Separate responsibilities and measure the actual implementations.
  Parse raw input once, call validators from operations and share equivalent decisions.
---

# Single responsibility from the first edit

Before editing, find the existing owner, its callers and sibling modules.
Measure the source and test files and functions you will change.
Use the actual checkout before your edits, including existing local changes.
For generated or shared copies, work at the maintained source.

**Separate work that can change independently.** Ask what could change while
the caller's job stays the same. A key binding can change independently of
confirmation rules or how a job gets queued. Let the handler route the key
and call the operation that owns the transition. A typed callback with no
raw input needs no parser.

Apply these rules from the first draft, including when projected growth
crosses a threshold. Apply every relevant rule.

- **File of 500 lines or more:** put a new independent responsibility in its
  existing module or a focused sibling. Leave only the necessary integration
  in the large file. Another method in the same class does not separate modules.
- **File over 1,000 lines before or after the change:** even within the same
  feature, implement each new independently maintainable step in another
  focused file. This includes helpers extracted while extending a long
  function. Keep only the integration for that behavior here, such as an
  import, registration, call and use of its result. For example, a controller
  may call a separate module to restore a selection. The matching rules and
  fallback decisions live there. A local fix to existing behavior can stay.
- **Function or method of 80 lines or more:** before extending a path or
  adding a branch, extract any independent step on that path into a
  callable with explicit inputs and a result or effect. Call it from the
  original path. Avoid passing the whole controller or capturing all its state.

Preserve public imports, state ownership,
packaging and installed entrypoints. Extract a decision or operation with a
specific purpose. Moving the same body behind a forwarding wrapper, renaming
it, cutting numbered chunks or compressing lines does not separate responsibilities.
Keep any necessary compatibility entrypoint thin and review the body it calls.
Remove superseded paths and avoid catch-all utilities.

**Make one decision in one place.** If the same logic exists, or would exist
after your change, in three or more places, stop before repeating it. Move that
logic to one owner, then make the change there. In an ordinary task, share only
logic the task changes; in a requested audit or refactor, share every confirmed
copy. For example, when many scripts paste the same
module-loading block, use normal imports or one small loader function instead
of patching every copy. When splitting a file, do not paste shared setup into
each new module.

Keep the shared piece small: prefer a plain function in an existing module,
or in a focused sibling when the size rules above require one. Do not add a class, framework, options or flags just to merge copies. Leave
code separate when it only looks alike, may change for different reasons, or
would be harder to read when shared. Repeated imports and calls to the shared
function are fine. Two short occurrences in total may stay, except acceptance
rules, classifications and calculations: share those at the second use, as
described under "Operations call rule owners".

Leave archived outputs, test fixtures, generated or vendored files, and
fallbacks that must run standalone as they are. Do not share code between
separately installed repositories unless one already owns it for the others;
report that duplication instead. If merging copies would change behavior,
report the difference instead of merging silently. If other copies must stay,
name them and say why in the handoff.

Before committing or handing off, remeasure the saved source against the
baseline. Follow moved code across files and count private implementations,
nested functions and tests independently, even behind a short public entrypoint.
Use syntax-aware definition spans where available. For a requested size limit,
scan the entire requested scope and resolve every remaining violation before
claiming success. Size alone otherwise triggers review. Keep cohesive code together.
Report each changed source or test file at 500+ lines and each changed
function at 80+ lines. Count physical lines, including the full definition
from signature through body. Include items meeting the threshold on either
side of the change, even after a reduction. For files over 1,000 lines,
review the added lines for decisions hidden in callbacks or call arguments.
Give the path, function where applicable and actual before → after line counts
(zero for a new or removed item). Name the extracted owner and call site,
or explain specifically why the changed steps must stay together. A generic
label like “orchestration” cannot justify leaving independent work inline.
State any unavailable baseline instead of guessing.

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
