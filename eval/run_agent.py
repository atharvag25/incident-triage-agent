"""Compare agent diagnoses against the saved baseline on the same synthetic cases."""

import argparse
import json
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone

from groq import Groq, GroqError

from app.agent.cli import configured_client
from app.agent.diagnosis import normalize_diagnosis
from app.agent.triage_agent import run_triage
from app.schemas.alert import Alert
from eval.run_baseline import DATASET, REPORT

VERIFICATION = DATASET.parent / "week4-verification.json"
EXPECTED_MODEL = "openai/gpt-oss-20b"
INTER_CASE_DELAY_SECONDS = 60
CASES_WITH_DIAGNOSTIC_RECORDS = {
    "cpu-production-critical",
    "cpu-noisy-low",
    "memory-high",
    "database-issue",
    "queue-backlog",
}
CASES_WITHOUT_USEFUL_DIAGNOSTIC_RECORDS = {
    "disk-high",
    "latency-high",
    "error-rate-high",
    "service-unavailable",
    "deployment-failed",
    "deployment-failed-prod",
    "network-issue",
}

def normalize_prediction(cause: str | None) -> str:
    return normalize_diagnosis(cause)


def _load_inputs() -> tuple[list[dict], dict]:
    records = json.loads(DATASET.read_text(encoding="utf-8"))
    saved = json.loads(REPORT.read_text(encoding="utf-8"))["per_case_results"]
    baseline = {row["case_id"]: row for row in saved}
    if (
        len(records) != 12
        or len(saved) != 12
        or len(baseline) != 12
        or {row["case_id"] for row in records} != set(baseline)
        or any(
            baseline[row["case_id"]]["expected_cause"] != row["expected_cause"]
            for row in records
        )
    ):
        raise ValueError("Dataset and baseline cases or labels differ")
    return records, baseline


def _is_rate_limited(row: dict) -> bool:
    failure = row.get("failure") or {}
    return (
        row["error"] == "rate_limited"
        or failure.get("http_status") == 429
        or failure.get("provider_code") == "rate_limit_exceeded"
    )


def _summarize(rows: list[dict], duration: float) -> dict:
    total = 12
    complete = len(rows) == total
    hits = sum(row["cause_match"] for row in rows)
    baseline_hits = sum(row["baseline_match"] for row in rows)
    groups = {}
    for name, case_ids, denominator in (
        (
            "with_diagnostic_records",
            CASES_WITH_DIAGNOSTIC_RECORDS,
            5,
        ),
        (
            "without_useful_diagnostic_records",
            CASES_WITHOUT_USEFUL_DIAGNOSTIC_RECORDS,
            7,
        ),
    ):
        selected = [row for row in rows if row["case_id"] in case_ids]
        groups[name] = {
            "cases_completed": len(selected),
            "accuracy_denominator": denominator,
            "matches": sum(row["cause_match"] for row in selected),
            "accuracy": (
                sum(row["cause_match"] for row in selected) / denominator
                if len(selected) == denominator
                else None
            ),
            "valid_unknowns": sum(
                row["predicted_cause"] == "unknown" for row in selected
            ),
            "escalations": sum(row["requires_human_review"] for row in selected),
            "execution_failures": sum(row["error"] is not None for row in selected),
        }

    tool_usage: dict[str, dict[str, int]] = {}
    for row in rows:
        for attempt in row["tool_history"]:
            name = attempt["name"] or "unrecognized"
            counts = tool_usage.setdefault(
                name, {"attempts": 0, "succeeded": 0, "failed": 0, "rejected": 0}
            )
            counts["attempts"] += 1
            counts[attempt["status"]] += 1

    usage_rows = [row["token_usage"] for row in rows]
    token_status = (
        "complete"
        if complete and all(item["status"] == "complete" for item in usage_rows)
        else "partial"
        if any(item["status"] != "unavailable" for item in usage_rows)
        else "unavailable"
    )
    return {
        "status": "completed" if complete else "incomplete",
        "total_cases": total,
        "cases_completed": len(rows),
        "baseline_matches": baseline_hits,
        "baseline_accuracy": baseline_hits / total,
        "agent_matches": hits,
        "agent_accuracy": hits / total if complete else None,
        "valid_structured_responses": sum(row["error"] is None for row in rows),
        "successful_analyses": sum(row["error"] is None for row in rows),
        "unknown": sum(row["predicted_cause"] == "unknown" for row in rows),
        "errors": sum(row["error"] is not None for row in rows),
        "validation_failures": sum(
            (row.get("failure") or {}).get("stage")
            in {"analysis_validation", "response_validation"}
            for row in rows
        ),
        "provider_failures": sum(
            (row.get("failure") or {}).get("stage")
            in {"provider_http", "provider_api", "sdk_request"}
            for row in rows
        ),
        "escalations": sum(row["requires_human_review"] for row in rows),
        "suppression": "not_measured",
        "model_requests": sum(row["model_requests"] for row in rows),
        "tool_calls": sum(row["tool_calls"] for row in rows),
        "diagnostic_tool_usage": tool_usage,
        "token_usage": {
            "status": token_status,
            "prompt_tokens": sum(item["prompt_tokens"] or 0 for item in usage_rows),
            "completion_tokens": sum(
                item["completion_tokens"] or 0 for item in usage_rows
            ),
            "total_tokens": sum(item["total_tokens"] or 0 for item in usage_rows),
        },
        "duration_seconds": round(duration, 3),
        "diagnostic_coverage_groups": groups,
        "per_case_results": rows,
    }


def evaluate(
    client: Groq,
    model: str,
    *,
    on_case: Callable[[dict], None] | None = None,
    inter_case_delay: float = 0,
) -> dict:
    records, baseline = _load_inputs()
    alerts = [Alert.model_validate(row["alert"]) for row in records]
    rows = []
    started = time.perf_counter()
    for record, alert in zip(records, alerts, strict=True):
        case_started = time.perf_counter()
        outcome = run_triage(alert, client=client, model=model)
        cause = outcome.analysis.likely_cause if outcome.analysis else None
        prediction = normalize_prediction(cause) if outcome.analysis else "error"
        expected = record["expected_cause"]
        original = baseline[record["case_id"]]["predicted_cause"]
        rows.append(
            {
                "case_id": record["case_id"],
                "expected_cause": expected,
                "baseline_cause": original,
                "baseline_match": original == expected,
                "raw_cause": cause,
                "predicted_cause": prediction,
                "confidence": outcome.analysis.confidence if outcome.analysis else None,
                "cause_match": prediction == expected,
                "is_noisy": record["is_noisy"],
                "offline_fixture_coverage": (
                    "with_diagnostic_records"
                    if record["case_id"] in CASES_WITH_DIAGNOSTIC_RECORDS
                    else "without_useful_diagnostic_records"
                ),
                "duration_seconds": round(time.perf_counter() - case_started, 3),
                **outcome.model_dump(exclude={"analysis"}),
            }
        )
        if on_case is not None:
            on_case(rows[-1])
        if _is_rate_limited(rows[-1]):
            break
        if len(rows) < len(records) and inter_case_delay > 0:
            time.sleep(inter_case_delay)

    report = _summarize(rows, time.perf_counter() - started)
    report.update({"model": model, "dataset": DATASET.name})
    if report["status"] != "completed" and rows and _is_rate_limited(rows[-1]):
        report["status"] = "stopped_rate_limit"
    return report


def _write_verification(payload: dict) -> None:
    temporary = VERIFICATION.with_name(f".{VERIFICATION.name}.tmp")
    try:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=True, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(VERIFICATION)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        required=True,
        help="Send all 12 synthetic incidents to Groq",
    )
    parser.parse_args(argv)
    client = None
    verification = None
    try:
        _load_inputs()
        client, model = configured_client()
        if model != EXPECTED_MODEL:
            raise ValueError("Configured model does not match the authorized model")
        verification = json.loads(VERIFICATION.read_text(encoding="utf-8"))
        started_at = datetime.now(timezone.utc).isoformat()
        verification["evaluation"] = {
            "status": "running",
            "started_at": started_at,
            "cases_completed": 0,
            "per_case_results": [],
        }
        _write_verification(verification)

        def persist_case(row: dict) -> None:
            current = verification["evaluation"]
            current["cases_completed"] += 1
            current["per_case_results"].append(row)
            _write_verification(verification)

        with client:
            report = evaluate(
                client,
                model,
                on_case=persist_case,
                inter_case_delay=INTER_CASE_DELAY_SECONDS,
            )
        verification["evaluation"] = {
            **report,
            "started_at": started_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        _write_verification(verification)
    except KeyboardInterrupt:
        if verification is not None:
            verification["evaluation"]["status"] = "interrupted"
            verification["evaluation"]["interrupted_at"] = datetime.now(
                timezone.utc
            ).isoformat()
            _write_verification(verification)
        print(
            "Evaluation interrupted; completed cases remain in the artifact."
        )
        return 130
    except (ValueError, OSError, KeyError, GroqError):
        if client is not None:
            client.close()
        print(
            "Check Groq configuration, evaluation data and saved baseline.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(report, indent=2))
    return 1 if report["errors"] or report["status"] != "completed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
