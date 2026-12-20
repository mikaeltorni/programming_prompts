---
name: logging
description: >-
  v0.0.15 — Every authored function, test and fixture prints parameters first
  after its docstring, before helper calls, validation or declarations, and
  prints each normal return safely. Use plain print(), with no logging modules or log files.
---

# Function entry and exit prints

Every function or method you create or edit, including constructors, tests,
fixtures and private helpers, uses builtin `print()` for its own entry and
normal exits. Lambdas and exception exits are exempt. Use no logging framework,
custom logger or log files.

When in-scope existing code lacks required diagnostics and can be fixed
independently, queue a separate Write code maintenance task as soon as the gap
is found. Instrument the existing behavior and commit the maintenance separately
as early as possible when commits are allowed. Add or update diagnostics
required by new or changed behavior in the Feature that introduces it.

Protect inputs and results at every print, including wrapper entry and exit.
Trace what callers pass and helpers return. A caller's redaction protects only
its own print. Replace credentials, private prompts and messages, and other
secrets with named redactions or safe metadata. Never dump environments or
session records. If a command, container or returned object may carry private
content, summarize it safely, e.g. `print("result=<redacted session>")`.
Keep ordinary values complete. Use `print(..., file=sys.stderr)`
when stdout carries a CLI result, JSON, a pipe protocol or captured data.
Preserve explicit silence requirements.

The first statement after the docstring prints every parameter's actual name
and safe value, including optional `None` values and receivers `self`/`cls`. Put this
print before parsing, validation, helper calls and `global`/`nonlocal`
declarations. A function with no parameters still prints an entry message,
such as `parameters=none`, before any declarations.
A constructor with `self` is not parameterless; `object.__repr__(self)` safely
identifies it without reading uninitialized fields or recursing through a
custom representation.

Immediately before each normal return, print its complete value subject to redaction.
For a tuple, print all elements or the tuple itself.
Before normal fallthrough, print `None`,
including at the end of constructors and assertion-only tests. A final
`print(None)` needs no additional `return None`. Nothing is required before
`raise`.
When a loop is the last work in a function, put that exit print after the loop.

A helper's prints do not cover its caller. Assign the result of `helper()`,
print its safe representation, then return the original result. Branches
may converge on one print and return. Test entry prints precede stdout capture,
and the exit print follows the last assertion.

```python
def update(value):
    """Replace stored state.

    Parameters: value - the new state.
    Returns: the stored state.
    """
    print(f"value={value}")
    global stored_state
    stored_state = value
    print(stored_state)
    return stored_state
```

Before committing or handing off, review changed definitions, including
nested callbacks, fixture builders and mocks. Match its signature to the first
print and trace early returns and fallthrough. Check the destination stream
and what the values can contain, including through object representations.
