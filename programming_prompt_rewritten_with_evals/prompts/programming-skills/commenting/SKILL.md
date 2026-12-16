---
name: commenting
description: >-
  v0.0.12 — Use whenever writing or editing Python (or other) functions: every
  function, including authored tests and fixtures, needs a description and
  same-line Parameters and Returns labels. Apply on every coding task.
---

# Function docstrings

Every function or method you create or edit, including tests, fixtures and
helpers, needs a docstring with:

- A short description of its purpose.
- `Parameters:` followed on the same line by each parameter and its meaning.
  Include `self`/`cls`; use `Parameters: none` for a parameterless function.
- `Returns:` followed on the same line by the return meaning, or `Returns: None`.

A long parameter list may continue after that first line has content. Blank
lines between sections and a trailing period are fine. `Args:` and labels
whose content starts on the next line do not satisfy this format. Lambdas are
exempt.

When in-scope existing code lacks required documentation and can be fixed
independently, queue a separate Write code maintenance task as soon as the gap
is found. Document the existing contract and commit the maintenance separately
as early as possible when commits are allowed. Document new functions and
changes to a function's contract in the Feature that makes those changes.

Write the complete docstring with the first saved draft. Use the language's
native documentation comment where docstrings are unavailable. Keep each
meaning concise and specific to the caller.

Before committing or handing off, follow changed hunks to their enclosing definitions and
inspect newly added definitions inside them too. Compare each signature
with its own labels, including nested callbacks, mocks, fixture builders and
test methods. A surrounding test's description cannot document its helpers.

When a later capability widens or changes what a function accepts or returns,
its earlier docstring becomes stale in that capability's cycle. Before that
commit, reread every docstring in the changed modules and rewrite each phrase
that still states the former limit: a type, sign, range, word-count or format
restriction. Check the parser, every operation helper and the entrypoint,
including helpers whose code did not change in this cycle; a docstring that
describes a limit the code no longer enforces fails even when its body is
untouched.

```python
def updated_count(value, count):
    """Return the updated count.

    Parameters: value - amount to add; count - current count.
    Returns: the updated count.
    """
    print(f"value={value}, count={count}")
    result = count + value
    print(result)
    return result
```

The prints illustrate compatibility with selected logging; commenting alone
does not require them.
