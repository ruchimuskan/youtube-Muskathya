"""Deterministic Python logical solver & validator for Hindi detective riddles.

Evaluates EVERY suspect as the hypothetical culprit, computes the truth value
of every statement and evidence rule, verifies puzzle constraints, ensures
EXACTLY ONE unique valid solution exists, and checks that zero hidden facts
or premature spoilers exist in the script.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RiddleValidationResult:
    passed: bool
    valid_solutions: list[str] = field(default_factory=list)
    truth_table: dict[str, dict[str, Any]] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "valid_solutions": self.valid_solutions,
            "truth_table": self.truth_table,
            "issues": self.issues,
        }


def evaluate_claim(
    claim: dict[str, Any],
    candidate_id: str,
    *,
    suspect_facts_by_candidate: dict[str, dict[str, Any]] | None = None,
) -> bool:
    """Deterministically evaluate a single formal claim assuming `candidate_id` is the culprit."""
    op = claim.get("op")
    if op == "is_culprit":
        return candidate_id == claim.get("target")
    if op == "not_culprit":
        return candidate_id != claim.get("target")
    if op == "in_set":
        return candidate_id in (claim.get("targets") or [])
    if op == "not_in_set":
        return candidate_id not in (claim.get("targets") or [])
    if op == "fact_matches":
        # True when the suspect's stated fact matches the reality under hypothesis `candidate_id`
        facts_map = (suspect_facts_by_candidate or {}).get(candidate_id, {})
        key = str(claim.get("fact_key", ""))
        return facts_map.get(key) == claim.get("expected")
    if op == "alibi_true_iff_not_culprit":
        # Suspect's alibi is physically possible only when `target` is NOT the culprit
        return candidate_id != claim.get("target")
    if op == "and":
        return all(
            evaluate_claim(sub, candidate_id, suspect_facts_by_candidate=suspect_facts_by_candidate)
            for sub in (claim.get("claims") or [])
        )
    if op == "or":
        return any(
            evaluate_claim(sub, candidate_id, suspect_facts_by_candidate=suspect_facts_by_candidate)
            for sub in (claim.get("claims") or [])
        )
    raise ValueError(f"Unsupported logical claim operator: {op!r}")


def validate_riddle_logic(puzzle: dict[str, Any]) -> RiddleValidationResult:
    """
    Exhaustively test all suspect candidates and verify that:
    1. All puzzle conditions are mathematically satisfied.
    2. Exactly ONE suspect is a valid solution and matches `correct_answer_id`.
    3. All required clues/facts are explicitly disclosed in the spoken script.
    4. The culprit is never prematurely leaked before the reveal.
    """
    issues: list[str] = []
    logic = puzzle.get("logic") or {}
    rule_type = logic.get("rule_type")
    if not rule_type:
        return RiddleValidationResult(
            passed=False,
            issues=["Missing logic.rule_type for deterministic validation"],
        )

    # Support IQ sequence & Escape-Room door puzzles where options A/B/C/D are evaluated directly
    if rule_type in ("iq_sequence", "escape_door"):
        options = puzzle.get("options") or []
        opt_ids = [o.get("id") for o in options if isinstance(o, dict) and o.get("id")]
        correct_id = puzzle.get("correct_answer_id")
        if len(opt_ids) < 3 or correct_id not in opt_ids:
            return RiddleValidationResult(
                passed=False,
                issues=[f"Invalid options {opt_ids} or correct_answer_id {correct_id!r}"],
            )
        eval_map = logic.get("option_validity") or {}
        valid_solutions = [oid for oid in opt_ids if eval_map.get(oid) is True]
        if len(valid_solutions) != 1 or valid_solutions[0] != correct_id:
            return RiddleValidationResult(
                passed=False,
                valid_solutions=valid_solutions,
                issues=[f"Expected unique solution {correct_id!r}, got {valid_solutions}"],
            )
        spoken_pre = " ".join(
            [puzzle.get("hook_hi", ""), puzzle.get("setup_hi", ""), puzzle.get("question_hi", "")]
            + [d.get("spoken_hi", "") for d in (puzzle.get("door_cards") or []) if isinstance(d, dict)]
            + [h.get("spoken_hi", "") for h in (puzzle.get("step_hints") or []) if isinstance(h, dict)]
        )
        for req_phrase in puzzle.get("required_disclosures") or []:
            if req_phrase and req_phrase not in spoken_pre:
                issues.append(f"Hidden clue not disclosed in script: {req_phrase!r}")
        if puzzle.get("ending_mode") == "comment_challenge":
            ans_name = puzzle.get("correct_answer_name", "")
            if ans_name and f"सही जवाब {ans_name}" in puzzle.get("ending_hi", ""):
                issues.append("Comment challenge ending must not reveal the answer.")
        return RiddleValidationResult(
            passed=(len(issues) == 0),
            valid_solutions=valid_solutions,
            truth_table={oid: {"valid": (oid == correct_id)} for oid in opt_ids},
            issues=issues,
        )

    suspects = puzzle.get("suspects") or []
    suspect_ids = [s.get("id") for s in suspects if isinstance(s, dict) and s.get("id")]
    if len(suspect_ids) < 2 or len(suspect_ids) > 4:
        return RiddleValidationResult(
            passed=False,
            issues=[f"Must have 2 to 4 suspects with IDs, got {len(suspect_ids)}"],
        )

    correct_id = puzzle.get("correct_answer_id")
    if correct_id not in suspect_ids:
        return RiddleValidationResult(
            passed=False,
            issues=[f"correct_answer_id {correct_id!r} not in suspect IDs {suspect_ids}"],
        )

    facts_by_cand = logic.get("suspect_facts_by_candidate") or {}
    required_evidence = logic.get("evidence_predicates") or []

    truth_table: dict[str, dict[str, Any]] = {}
    valid_solutions: list[str] = []

    for cand in suspect_ids:
        stmt_evals: dict[str, bool] = {}
        try:
            for s in suspects:
                sid = s["id"]
                claim = s.get("claim")
                if not isinstance(claim, dict):
                    raise ValueError(f"Suspect {sid} missing formal 'claim'")
                stmt_evals[sid] = evaluate_claim(
                    claim, cand, suspect_facts_by_candidate=facts_by_cand
                )
            evidence_ok = all(
                evaluate_claim(ev, cand, suspect_facts_by_candidate=facts_by_cand)
                for ev in required_evidence
            )
        except Exception as exc:
            return RiddleValidationResult(
                passed=False,
                issues=[f"Logic evaluation error under candidate {cand}: {exc}"],
            )

        false_count = sum(1 for v in stmt_evals.values() if not v)
        true_count = sum(1 for v in stmt_evals.values() if v)
        culprit_stmt = stmt_evals[cand]
        innocents_all_true = all(stmt_evals[sid] for sid in suspect_ids if sid != cand)

        if rule_type == "culprit_lies_others_truth":
            cond_ok = (not culprit_stmt) and innocents_all_true
        elif rule_type == "exactly_one_liar":
            must_culprit_lie = bool(logic.get("culprit_must_lie", False))
            cond_ok = (false_count == 1) and ((not culprit_stmt) if must_culprit_lie else True)
        elif rule_type == "exactly_k_liars":
            k = int(logic.get("liar_count", 1))
            must_culprit_lie = bool(logic.get("culprit_must_lie", False))
            cond_ok = (false_count == k) and ((not culprit_stmt) if must_culprit_lie else True)
        elif rule_type == "only_one_truth_teller":
            must_culprit_lie = bool(logic.get("culprit_must_lie", True))
            cond_ok = (true_count == 1) and ((not culprit_stmt) if must_culprit_lie else True)
        elif rule_type == "evidence_elimination":
            # In evidence/alibi/observation puzzles, the culprit is the one whose alibi/claim is false
            # and/or matches all evidence predicates uniquely
            cond_ok = (not culprit_stmt) and evidence_ok
            if logic.get("innocents_must_be_true", True):
                cond_ok = cond_ok and innocents_all_true
        else:
            return RiddleValidationResult(
                passed=False,
                issues=[f"Unknown rule_type: {rule_type!r}"],
            )

        cand_valid = bool(cond_ok and evidence_ok)
        truth_table[cand] = {
            "statements_truth": stmt_evals,
            "evidence_ok": evidence_ok,
            "false_count": false_count,
            "true_count": true_count,
            "valid": cand_valid,
        }
        if cand_valid:
            valid_solutions.append(cand)

    if len(valid_solutions) == 0:
        issues.append("Zero valid solutions exist under puzzle conditions.")
    elif len(valid_solutions) > 1:
        issues.append(f"Ambiguous puzzle: multiple valid solutions {valid_solutions}.")
    elif valid_solutions[0] != correct_id:
        issues.append(
            f"Declared answer {correct_id!r} disagrees with solved answer {valid_solutions[0]!r}."
        )

    # Check options match suspects
    options = puzzle.get("options") or []
    opt_ids = [o.get("id") for o in options if isinstance(o, dict)]
    if set(opt_ids) != set(suspect_ids):
        issues.append(f"Options IDs {opt_ids} do not match suspects {suspect_ids}.")

    # Check no hidden clues: every required disclosure phrase must appear in visible/spoken text
    spoken_pre_reveal = " ".join(
        [
            puzzle.get("hook_hi", ""),
            puzzle.get("setup_hi", ""),
            puzzle.get("rules_hi", ""),
            " ".join(s.get("spoken_hi", "") for s in suspects),
            " ".join(s.get("statement_hi", "") for s in suspects),
            puzzle.get("question_hi", ""),
        ]
    )
    for req_phrase in puzzle.get("required_disclosures") or []:
        if req_phrase and req_phrase not in spoken_pre_reveal:
            issues.append(f"Hidden clue not disclosed in script: {req_phrase!r}")

    # Check no premature answer leak before reveal
    ending_mode = puzzle.get("ending_mode", "comment_challenge")
    correct_name = next((s.get("name", "") for s in suspects if s.get("id") == correct_id), "")
    for leak_phrase in (
        f"सही जवाब {correct_name}",
        f"असली चोर {correct_name} है",
        f"असली अपराधी {correct_name} है",
        f"झूठ {correct_name} बोल रहा है",
    ):
        if leak_phrase in spoken_pre_reveal:
            issues.append(f"Premature spoiler leaked before countdown: {leak_phrase!r}")

    if ending_mode == "comment_challenge":
        ending_txt = puzzle.get("ending_hi", "")
        if correct_name and (
            f"सही जवाब {correct_name}" in ending_txt
            or f"असली चोर {correct_name} है" in ending_txt
            or f"असली अपराधी {correct_name} है" in ending_txt
        ):
            issues.append("Comment challenge ending must not reveal the answer.")

    return RiddleValidationResult(
        passed=(len(issues) == 0 and len(valid_solutions) == 1 and valid_solutions[0] == correct_id),
        valid_solutions=valid_solutions,
        truth_table=truth_table,
        issues=issues,
    )
