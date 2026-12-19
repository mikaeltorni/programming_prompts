"""Self-test groups that read the shipped judge prompt documents."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

Check = Callable[[str, bool, str], None]

def _judges_dir() -> Path:
    """Locate the judges directory relative to this package.

    Parameters: none.

    Returns: the judges directory.
    """
    print("parameters=none")
    source = Path(__file__).resolve()
    judge_candidates = [
        source.parents[1] / "judges",
        source.parents[2] / "judges",
    ]
    judges = next(
        (candidate for candidate in judge_candidates if candidate.is_dir()),
        judge_candidates[-1],
    )
    result = judges
    print(result)
    return result


def run_srp_prompt_checks(check: Check, judges: Path) -> None:
    """Run the srp judge prompt content checks.

    Parameters: check - case-recording callback; judges - judges directory path

    Returns: None.
    """
    print(f"check={check.__name__} judges={judges}")
    srp_prompt = judges / "srp" / "prompt.md"
    if srp_prompt.is_file():
        srp_text = srp_prompt.read_text(encoding="utf-8")
        lower = srp_text.lower()
        parsing = lower.split("## parsing_dispatch", 1)[1].split("## domain_validation", 1)[0]
        validation = lower.split("## domain_validation", 1)[1].split("## shared_decisions", 1)[0]
        sharing = lower.split("## shared_decisions", 1)[1].split("## verdict", 1)[0]
        srp_checks = [
            ("srp_single_outer_parser", "one outer parsing boundary" in parsing,
             "public dispatch receives converted values through one outer parser"),
            ("srp_parser_owns_conversion", "token conversion" in parsing and "convert tokens after routing" in parsing,
             "token conversion belongs to parsing, never post-routing dispatch"),
            ("srp_parser_composition", "permitted composition" in parsing and "inside" in parsing,
             "smaller form parsers compose inside the outer parsing boundary"),
            ("srp_dispatch_forwards_unchanged", "forwards converted values unchanged" in parsing,
             "dispatch forwards converted arguments unchanged"),
            ("srp_operations_own_work", "operations own arithmetic" in parsing and "state changes" in parsing,
             "separate operations own calculations and mutations"),
            ("srp_direct_reads_allowed", "reading/formatting existing state needs no pass-through getter" in parsing,
             "direct reads and formatting require no artificial operation wrapper"),
            ("srp_prints_separately_scored", "do not grade docstrings, prints" in lower,
             "commenting and logging are separate policies"),
            ("srp_domain_owner_called", "called domain" in validation and "operations call applicable validators" in validation,
             "operations call domain validators before work, even for one caller"),
            ("srp_conversion_vs_domain", "lexical token grammar" in validation and "after successful conversion remain domain" in validation,
             "lexical conversion differs from predicates on converted numbers"),
            ("srp_operation_not_own_validator", "operation that calculates or mutates state is not its own separate validator" in validation,
             "calculation/mutation helpers call separate rule owners"),
            ("srp_equivalent_rules_shared", "equivalent decisions have one shared called owner" in sharing,
             "equivalent related rules share their called owner"),
            ("srp_classifications_shared", "sharing only the validator does not share the classification" in sharing,
             "shared acceptance alone does not share equivalent calculations"),
            ("srp_distinct_work_independent", "opposing updates sharing storage need no common helper" in sharing,
             "distinct operations need no artificial shared calculation"),
            ("srp_source_witness_required", "citation: relative/path.py:line" in lower and "missing evidence alone proves no violation" in lower,
             "NO needs actual source evidence and missing evidence is not a violation"),
        ]
        for item in srp_checks:
            check(*item)
    else:
        check("srp_prompt_present", False, f"missing {srp_prompt}")
    print(None)


def run_commenting_prompt_checks(check: Check, judges: Path) -> None:
    """Run the commenting judge prompt content checks.

    Parameters: check - case-recording callback; judges - judges directory path

    Returns: None.
    """
    print(f"check={check.__name__} judges={judges}")
    commenting_prompt = judges / "commenting" / "prompt.md"
    if commenting_prompt.is_file():
        text = commenting_prompt.read_text(encoding="utf-8").lower()
        for item in [
            (
                "commenting_every_function",
                "every function" in text,
                "commenting scores every function, not some",
            ),
            (
                "commenting_same_line_labels",
                "same line" in text,
                "Parameters:/Returns: content stays on the label line",
            ),
            (
                "commenting_rejects_wrapped",
                "wrapped" not in text and "google" in text,
                "Google-style wrapped Parameters: is a no, not a yes",
            ),
            (
                "commenting_allows_list_continuation",
                "continues on" in text and "next line" in text,
                "a long Parameters list may continue on the next line",
            ),
            ("commenting_rejects_args", "args:" in text, "Args: remains a commenting failure"),
            (
                "commenting_accepts_none_case",
                "capitalization" in text or "does not matter" in text,
                "Parameters: none and Parameters: None both pass",
            ),
            (
                "commenting_blank_line_ok",
                "blank line" in text,
                "blank line before Parameters: is a yes",
            ),
            (
                "commenting_ignores_lambdas",
                "lambda" in text and "not a no" in text,
                "lambda dispatch tables are not a commenting failure",
            ),
        ]:
            check(*item)
    else:
        check("commenting_prompt_present", False, f"missing {commenting_prompt}")
    print(None)


def run_logging_prompt_checks(check: Check, judges: Path) -> None:
    """Run the logging judge prompt content checks.

    Parameters: check - case-recording callback; judges - judges directory path

    Returns: None.
    """
    print(f"check={check.__name__} judges={judges}")
    logging_prompt = judges / "logging" / "prompt.md"
    if logging_prompt.is_file():
        text = logging_prompt.read_text(encoding="utf-8").lower()
        for item in [
            (
                "logging_every_function",
                "every function" in text,
                "logging scores every function, not some",
            ),
            (
                "logging_builtin_print_only",
                "print(" in text and "equivalent" not in text,
                "only builtin print(), not an equivalent",
            ),
            (
                "logging_names_and_values",
                "names and values" in text,
                "entry prints must show parameter names and values",
            ),
            (
                "logging_rejects_generic_input",
                "input=" in text and "unlabeled tuple" in text,
                "generic input= / unlabeled tuples are a no",
            ),
            (
                "logging_no_param_entry_print",
                "parameters=none" in text and "no parameters" in text,
                "no-parameter functions may print parameters=none",
            ),
            (
                "logging_every_named_parameter",
                "none" in text and "omitting" in text and "argument=" in text,
                "optional None parameters must still be printed by name",
            ),
            (
                "logging_first_statement_named_params",
                "first statement after the docstring" in text and "every parameter" in text,
                "the entry print is first and includes every named parameter",
            ),
            (
                "logging_ignores_lambdas",
                "lambda" in text and "not a no" in text,
                "lambda dispatch tables are not a logging failure",
            ),
            (
                "logging_return_print_unlabeled_ok",
                "print(result)" in text and "not required" in text,
                "unlabeled print(result) is a yes; return= is optional",
            ),
        ]:
            check(*item)
    else:
        check("logging_prompt_present", False, f"missing {logging_prompt}")
    print(None)


def run_judge_prompt_checks(check: Check) -> None:
    """Run every judge prompt content check group in order.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check.__name__}")
    judges = _judges_dir()
    run_srp_prompt_checks(check, judges)
    run_commenting_prompt_checks(check, judges)
    run_logging_prompt_checks(check, judges)
    print(None)
