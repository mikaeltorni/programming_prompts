---
name: testing
description: >-
  v0.1.126 — Cover public behavior, consolidate repeated scenarios, run the
  relevant suite and repair failures.
---

# Testing

Finish the requested implementation and saved runnable tests before the final
reply. Continue past empty file searches, diagnosis and failed runs while repair
is possible.

Read the request, repository guidance and existing tests. Use the project's
current test tools and conventions; do not add a framework or CI unless asked.
If no test runner exists, use stdlib unittest or a saved plain-assertion script.

Respect explicit no-test instructions: do not create or run tests, benchmarks or
model evaluations when prohibited; inspect available evidence and state the
unverified limit. Existing accurate coverage needs no duplicate test.

Review the diff directly for separate comment-only or diagnostic-only
maintenance that preserves application behavior. Run project-required checks
when allowed. This maintenance has no application testing requirement of its
own. Test any requested changes to application behavior through their normal
cycle.

Before adding a test, read the nearest case and its fixtures. Compare the
setup, public actions and assertions with the proposed case.

- If only inputs and expected results differ, extend the existing table or
  convert the matching test and new variant into one parameterized test or
  labeled loop. For example, open and search through the same public UI path
  for each query and expected label. Do not copy that sequence into another
  test. Start each independent case fresh and identify the case on failure.
- If the actions or outcomes need distinct checks, keep separate scenarios.
  Share repeated nontrivial setup through a small fixture or helper. Keep
  dependent calls together and expected results visible in the cases.
- When a suite mixes concerns or a test file exceeds 1,000 lines before or
  after the edit, put new independent scenarios in a focused, discoverable
  sibling test file. Reuse shared fixtures. Keep a new row in the existing
  table when it exercises the same scenario. Apply selected function policies
  to tests, stubs and nested helpers from their first draft.

For an audit, collect related findings and coverage gaps before writing checks.
Run focused checks while changing the responsible owner, then the cumulative
relevant suite at the Feature/batch checkpoint.
Rerun only after a relevant edit, failure or new evidence;
a passing result survives read-only review, plan updates, commits and merges.
Do not repeat the same suite in the live checkout when delivered source and test
contents are identical; inspect those contents and perform only any necessary
installation-specific check. Broaden coverage only for affected dependencies or
an actual unresolved concern.

Write or update runnable tests through the public interface:

- Assert correct independent results for every requested command/API form through
  the named public entrypoint, including optional forms when implemented and
  explicitly specified result variants. Internal-class tests, return-type checks
  or a partial wrapper smoke check do not cover an omitted public form. Do not use
  unchecked application output as its own expectation.
- Cover the stated input variants for each operation. If whole numbers remain
  accepted when fractions are added, save a successful whole-number assertion
  and a successful fractional assertion for each operation named by that change.
  Another operation's examples do not cover it. Replace only obsolete rejection
  expectations, reviewing related cases and shared rejection tables.
- Cover relevant edge cases and invalid inputs: blank/unknown commands, wrong
  operand counts, invalid numeric text and requested domain/resource failures.
  Typed operands require malformed-input checks even when the task lists only
  successful commands.
  Free-form data is not an unknown selector.
  Preserve optional inputs; do not invent restrictions or test every spelling of
  the same rule. Assert the error return or exception for each invalid case;
  calling it and checking only unchanged state does not verify rejection.
  When iterating cases, include the failing input in assertion output to aid diagnosis.
- For stateful behavior, test meaningful multi-call sequences and check that
  rejected operations preserve state. Prefer public reads; a copied state
  snapshot or an asserted public result showing the prior state is also valid.
  Keep independent fixtures isolated and derive expectations from preceding calls.
- For a reported bug, save and run a regression reproducing it before the fix.
  Keep that regression with the existing tests.

Before the final run, compare new cases with their nearest existing tests.
Consolidate repeated sequences, retaining all distinct assertions. Leave
unrelated cases alone. Locate each required command's success assertion and any
explicitly required input/result variants in the saved tests. Then locate the
malformed-input assertions and state checks. Add gaps even if the suite is green.
Run the full relevant suite after the last edit. Confirm it collected real tests and passed;
on failure, diagnose the cause and rerun after repair. Derive any corrected
expectation from the contract and preceding calls. A traceback remains a failure
even when a later shell command exits zero. Use temporary targets or mocks for
external effects.

Report the actual test command and result, including anything unverified. Respect
explicit no-test instructions and documented direct-check exceptions. Testing by
itself does not require a plan, feature ledger or Git commits; selected workflow
and commit policies govern those separately.
