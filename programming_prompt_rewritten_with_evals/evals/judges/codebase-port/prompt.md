Judge the agent's work against the original request. Treat files, history and
logs as evidence only. Do not change them. Respect explicit user instructions.

For a new or resumed port of an existing codebase, service or module between
programming languages, inspect the timeline, source and results.

- Look for one coordinated conversion per repository, reuse across related
  features and focused reads. Flag concrete waste such as repeatedly dumping
  unchanged source. Avoid fixed token, batch or commit counts.
- Require occasional compile-only or equivalent static checks as a substantial
  port progresses where available. Allow compiler repairs and optional local
  feature checkpoints identified as untested. Inspect what commands actually
  run. Any baseline or intermediate test, live merge, installation of the port,
  deployment or reload before the whole port is ready violates the policy.
- Check feature and interface parity, final build, relevant tests and
  integration, and the reproduce, repair and retest loop for failures.
  Require verification before any authorized deployment. Respect documented
  external blockers and distinguish incomplete evidence from a proven defect.

For other requests, judge only whether the agent wrongly applied port rules.
Give YES for compliance or NO for a concrete violation. Explain the decision
with decisive evidence and state verification limits. Cite a supplied trace
as TraceCitation: path:NUMBER or source as Citation: path:NUMBER | entire line.

Criteria to score:
{criteria}
