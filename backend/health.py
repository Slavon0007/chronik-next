"""Per-source collection diagnostics and publication regression checks."""
from datetime import datetime, timezone
import json
from pathlib import Path


def load_baseline(path):
    if not path:
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def source_health(records, baseline, today):
    previous_summary = baseline.get("summary", {})
    previous = {row["slug"]: row for row in previous_summary.get("health", {}).get("sources", [])}
    old_counts = previous_summary.get("source_counts", {})
    result = []
    for record in records:
        row = dict(record)
        old = previous.get(row["slug"], {})
        prior_count = old.get("extracted", old_counts.get(row["slug"]))
        row["previous_extracted"] = prior_count
        row["last_success_at"] = old.get("last_success_at")
        flags = []
        if row["errors"]:
            flags.append("fetch_or_parse_error")
        elif row["extracted"] == 0:
            flags.append("no_events_extracted")
        if prior_count is not None and prior_count >= 5 and row["extracted"] < prior_count * 0.4:
            flags.append("extraction_drop_over_60_percent")
        if row["invalid"]:
            flags.append("invalid_events_rejected")
        if row["without_location"]:
            flags.append("events_without_location")
        if row.get("budget_reached"):
            flags.append("page_budget_reached")
        if not row["errors"] and row["extracted"]:
            row["last_success_at"] = datetime.now(timezone.utc).isoformat()
        row["flags"] = flags
        row["status"] = "error" if row["errors"] else "warning" if flags else "ok"
        result.append(row)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "date": today.isoformat(),
        "status": "degraded" if any(row["status"] != "ok" for row in result) else "ok",
        "sources": result,
    }


def publication_check(events, baseline, today):
    current_before = [event for event in baseline.get("events", [])
                      if str(event.get("end_date", "")) >= today.isoformat()]
    before = len(current_before)
    # Compare remaining upcoming events, not the previous raw count: expired
    # events may legitimately disappear in large numbers after a weekend.
    blocked = before >= 20 and len(events) < before * 0.4
    return {"previous_active": before, "current_active": len(events),
            "blocked": blocked, "reason": "active_catalogue_drop_over_60_percent" if blocked else ""}


def write_report(report, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def markdown_report(report):
    lines = ["## Collector health", "", f"Status: **{report['status']}**", "",
             "| Source | Pages | Extracted | Upcoming | Located | Flags |",
             "|---|---:|---:|---:|---:|---|"]
    for row in report["sources"]:
        name = row["slug"].replace("|", " ")
        flags = ", ".join(row["flags"]) or "ok"
        lines.append(f"| {name} | {row['pages']} | {row['extracted']} | {row['upcoming']} | {row['located']} | {flags} |")
    publication = report.get("publication", {})
    if publication:
        lines += ["", f"Active catalogue: {publication['previous_active']} → {publication['current_active']}."]
        if publication["blocked"]:
            lines += ["Publication blocked: unexpected loss of more than 60% of upcoming events."]
    return "\n".join(lines) + "\n"


def main():
    import argparse
    import os
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    report = load_baseline(args.report)
    if not report.get("sources"):
        if report.get("status") == "blocked":
            print("::warning title=Collector publication blocked::" + report.get("reason", "unknown"))
        return 0
    text = markdown_report(report)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(text)
    for row in report["sources"]:
        if row["flags"]:
            print(f"::warning title=Collector {row['slug']}::{', '.join(row['flags'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
