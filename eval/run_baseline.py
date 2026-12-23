import json
from pathlib import Path

from app.agent.rules import classify_alert
from app.schemas.alert import Alert

DATASET = Path("data/evaluation/incidents.json")
REPORT = Path("data/evaluation/baseline_results.json")



def normalize_cause(likely_cause):
    text = likely_cause.lower()

    if "transient cpu spike" in text:
        return "transient_cpu_spike"
    if "resource saturation" in text:
        return "resource_saturation"
    if "memory pressure" in text:
        return "memory_pressure"
    if "disk capacity pressure" in text:
        return "disk_capacity_pressure"
    if "request latency" in text:
        return "request_latency"
    if "application error rate" in text:
        return "elevated_error_rate"
    if "service unavailable" in text:
        return "service_unavailable"
    if "deployment failed during health check" in text:
        return "deployment_health_check_failure"
    if "deployment failed during startup" in text:
        return "deployment_startup_failure"
    if "database connectivity" in text:
        return "database_connectivity"
    if "queue backlog" in text:
        return "queue_backlog"
    if "network degradation" in text:
        return "network_degradation"

    return "unclassified"



def main():
    records = json.loads(DATASET.read_text(encoding="utf-8"))
    results = []

    for record in records:
        alert = Alert.model_validate(record["alert"])
        triage = classify_alert(alert)
        predicted_cause = normalize_cause(triage.likely_cause)

        results.append({
            "case_id": record["case_id"],
            "expected_cause": record["expected_cause"],
            "predicted_cause": predicted_cause,
            "cause_match": (
                predicted_cause == record["expected_cause"]
            ),
            "is_noisy": record["is_noisy"],
            "suppressed": (
                not triage.requires_human_review
            ),
            "severity_source": triage.assessed_severity.value,
        })

    total = len(results)
    matches = sum(item["cause_match"] for item in results)
    noisy_total = sum(item["is_noisy"] for item in results)
    noisy_suppressed = sum(
        item["is_noisy"] and item["suppressed"]
        for item in results
    )

    report = {
        "dataset": str(DATASET),
        "total_cases": total,
        "diagnosis_exact_match": {
            "correct": matches,
            "total": total,
            "accuracy": round(matches / total, 4) if total else 0,
        },
        "noisy_alert_suppression": {
            "suppressed": noisy_suppressed,
            "noisy_cases": noisy_total,
            "rate": (
                round(noisy_suppressed / noisy_total, 4)
                if noisy_total else None
            ),
        },
        "severity": {
            "status": "not_scored",
            "reason": "Classifier preserves source severity; "
                      "it does not independently predict severity.",
            "source_severity_copied_cases": total,
        },
        "root_cause_top_3": "not_measured",
        "per_case_results": results,
    }

    REPORT.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Cases evaluated: {total}")
    print(
        f"Diagnosis exact match: {matches}/{total} "
        f"({report['diagnosis_exact_match']['accuracy']:.1%})"
    )
    print(
        f"Noisy alerts suppressed: "
        f"{noisy_suppressed}/{noisy_total}"
    )
    print("Severity accuracy: NOT MEASURED")
    print("Root-cause top-3: NOT MEASURED")
    print(f"Report saved: {REPORT}")


if __name__ == "__main__":
    main()
