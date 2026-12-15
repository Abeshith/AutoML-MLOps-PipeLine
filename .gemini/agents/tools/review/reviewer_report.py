#!/usr/bin/env python3
"""
AY — Consolidated Quality & Diagnosis Report Generator
Accurately parses Sentinel, Code Sentry, and RCA Oracle reports without false-positive
legend matches.
"""

import datetime
import os
import pathlib
import re
import sys

GREEN = '\033[0;32m'
YELLOW = '\033[1;33m'
RED = '\033[0;31m'
CYAN = '\033[0;36m'
NC = '\033[0m'


def log_info(msg):
    print(f"{GREEN}[INFO]{NC} {msg}")


def log_warn(msg):
    print(f"{YELLOW}[WARN]{NC} {msg}")


def log_error(msg):
    print(f"{RED}[ERROR]{NC} {msg}", file=sys.stderr)


def log_success(msg):
    print(f"{GREEN}[  ✔  ]{NC} **{msg}**")


def find_latest_report(pattern, directory):
    path = pathlib.Path(directory)
    if not path.exists():
        return None
    files = [
        f for f in path.glob(pattern)
        if f.name.lower() not in ("readme.md", "AY_consolidated_report.md")
    ]
    if not files:
        return None
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return files[0]


def extract_section(content, section_title, next_section_title=None):
    lines = content.replace("\r\n", "\n").split('\n')
    extracted = []
    started = False
    for line in lines:
        if not started:
            if section_title.lower() in line.lower() and ('##' in line or '# ' in line or 'h1.' in line or 'h2.' in line):
                started = True
                extracted.append(line)
        else:
            if next_section_title and next_section_title.lower() in line.lower() and ('##' in line or '# ' in line or 'h2.' in line):
                break
            extracted.append(line)
    return '\n'.join(extracted).strip() if extracted else ""


def parse_sentry_gate(content):
    """Accurately parses Critical Exposures, Merge Recommendation, and Commit Gate without legend false-positives."""
    text = content.replace("\r\n", "\n")

    # 1. Check Commit Gate explicitly
    commit_blocked = bool(
        re.search(r'\*\*Commit Gate\*\*\s*\|\s*`?(?:🔴\s*)?BLOCKED', text, re.IGNORECASE)
        or re.search(r'Commit Gate Status:\s*`?(?:🔴\s*)?BLOCKED', text, re.IGNORECASE)
    )

    # 2. Check Merge Recommendation row explicitly
    merge_rejected = False
    merge_warn = False
    merge_row = re.search(r'\|\s*\*\*Merge Recommendation\*\*\s*\|\s*([^|\n]+)\|', text, re.IGNORECASE)
    if merge_row:
        cell = merge_row.group(1)
        if "reject" in cell.lower() and "approve" not in cell.lower():
            merge_rejected = True
        elif "conditions" in cell.lower() or "🟡" in cell:
            merge_warn = True

    # 3. Check Critical Exposures count in Final Executive Summary table
    crit_count = 0
    crit_row = re.search(r'\|\s*\*\*🔴\s*Critical Exposures\*\*\s*\|\s*`?(\d+)`?', text)
    if crit_row:
        crit_count = int(crit_row.group(1))
    else:
        # Count actual bullet items under '#### 🔴 Critical Issues' sections
        for block in re.findall(r'####\s*🔴\s*Critical Issues\s*\n(.*?)(?=\n####|\n###|\n---|\Z)', text, re.DOTALL):
            bullets = [
                ln for ln in block.splitlines()
                if ln.strip().startswith("- ") and "<Detailed description" not in ln and "None" not in ln
            ]
            crit_count += len(bullets)

    # 4. Check Structural Gaps / Important Warnings count
    warn_count = 0
    warn_row = re.search(r'\|\s*\*\*🟡\s*Structural Gaps\*\*\s*\|\s*`?(\d+)`?', text)
    if warn_row:
        warn_count = int(warn_row.group(1))
    else:
        for block in re.findall(r'####\s*🟡\s*Important Improvements\s*\n(.*?)(?=\n####|\n###|\n---|\Z)', text, re.DOTALL):
            bullets = [
                ln for ln in block.splitlines()
                if ln.strip().startswith("- ") and "<Detailed description" not in ln and "None" not in ln
            ]
            warn_count += len(bullets)

    if commit_blocked or merge_rejected or crit_count > 0:
        reasons = []
        if merge_rejected:
            reasons.append("Merge Recommendation: REJECT")
        if commit_blocked:
            reasons.append("Commit Gate: BLOCKED")
        if crit_count > 0:
            reasons.append(f"{crit_count} Critical Exposure(s)")
        return f"🔴 BLOCKED ({', '.join(reasons)})", True

    if merge_warn or warn_count > 0:
        return f"🟡 PASS WITH CONDITIONS ({warn_count} Important Improvement(s))", False

    return "🟢 CLEAN", False


def generate_consolidated_report(output_path):
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")
    print(f"🛡️  {GREEN}**AY Consolidated Quality Report Generator**{NC}")
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

    reviews_dir = pathlib.Path(".gemini/reviews")
    alternative_dir = pathlib.Path(".gemini/agents/tools/review")

    sentinel_report = find_latest_report("review_*.md", reviews_dir) or find_latest_report("review_*.md", alternative_dir)
    sentry_report = find_latest_report("*code-review-checklist.md", reviews_dir) or find_latest_report("*code-review-checklist.md", alternative_dir)
    rca_report = find_latest_report("rca_*.md", reviews_dir) or find_latest_report("rca_*.md", alternative_dir)

    report_data = {
        "metadata": {
            "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "user": os.getenv("USERNAME") or os.getenv("USER") or "AY Developer",
        },
        "sentinel": {"status": "⚪ NOT RUN", "details": "_No Acceptance Sentinel report generated for this run._"},
        "sentry": {"status": "⚪ NOT RUN", "details": "_No Code Sentry report generated for this run._"},
        "rca": {"status": "⚪ NOT RUN", "details": "_No RCA Oracle report generated for this run._"},
    }

    sentinel_blocked = False
    sentry_blocked = False
    any_gate_ran = False

    if sentinel_report:
        any_gate_ran = True
        log_info(f"Found Acceptance Sentinel Report: {sentinel_report.name}")
        content = sentinel_report.read_text(encoding="utf-8")
        status_match = re.search(r'\|\s*\*\*System Module\*\*\s*\|\s*`([^`]+)`', content)
        module = status_match.group(1) if status_match else "N/A"
        sentinel_blocked = bool(
            re.search(r'Commit Gate(?: Status)?\s*[:|]\s*`?(?:🔴\s*)?BLOCKED', content, re.IGNORECASE)
        )
        report_data["sentinel"]["status"] = "🔴 BLOCKED (Commit Gate Failed)" if sentinel_blocked else "🟢 COMPLETED"
        report_data["sentinel"]["details"] = (
            f"**Source File:** `{sentinel_report.name}`\n**System Module:** `{module}`\n\n"
            + (extract_section(content, "Requirement Coverage Analysis", "Active File Changes") or "_Summary extracted._")
        )

    if sentry_report:
        any_gate_ran = True
        log_info(f"Found Code Sentry Report: {sentry_report.name}")
        content = sentry_report.read_text(encoding="utf-8")
        sentry_status, sentry_blocked = parse_sentry_gate(content)
        report_data["sentry"]["status"] = sentry_status
        report_data["sentry"]["details"] = (
            f"**Source File:** `{sentry_report.name}`\n\n"
            + (extract_section(content, "Final Executive Summary") or extract_section(content, "Impact Matrix", "Detailed Component"))
        )

    if rca_report:
        log_info(f"Found RCA Oracle Report: {rca_report.name}")
        content = rca_report.read_text(encoding="utf-8")
        report_data["rca"]["status"] = "🟢 COMPLETED"
        report_data["rca"]["details"] = (
            f"**Source File:** `{rca_report.name}`\n\n"
            + (extract_section(content, "Diagnostic Summary", "Discovered Code Evidence") or "_RCA completed._")
        )

    is_blocked = False
    if not any_gate_ran:
        unified_status = "🔴 BLOCKED (No Code Sentry or Acceptance Sentinel report found)"
        is_blocked = True
    elif sentinel_blocked or sentry_blocked:
        unified_status = "🔴 BLOCKED (Unresolved critical exposures or blocked commit gate)"
        is_blocked = True
    elif "🟡" in report_data["sentry"]["status"]:
        unified_status = "🟡 PASS WITH CONDITIONS (Important improvements noted)"
    else:
        unified_status = "🟢 PASS (All Executed Quality Gates Green)"

    consolidated_md = f"""# 🛡️ CGI AY — Consolidated Quality & Diagnosis Report

## 📊 Executive Quality Summary

| Metadata Attribute | Details / Value |
| :--- | :--- |
| **Analysis Timestamp** | `{report_data["metadata"]["date"]}` |
| **Triggered By** | `{report_data["metadata"]["user"]}` |
| **Unified Status** | **{unified_status}** |

---

## 🚦 AY Specialist Reports Overview

| Specialist Agent | Status / Severity | Source Report |
| :--- | :--- | :--- |
| **🛡️ Acceptance Sentinel** | {report_data["sentinel"]["status"]} | `{sentinel_report.name if sentinel_report else 'N/A'}` |
| **🔬 Code Sentry** | {report_data["sentry"]["status"]} | `{sentry_report.name if sentry_report else 'N/A'}` |
| **🔍 RCA Oracle** | {report_data["rca"]["status"]} | `{rca_report.name if rca_report else 'N/A'}` |

---

## 🛡️ 1. Acceptance Sentinel (Requirement Coverage)

{report_data["sentinel"]["details"]}

---

## 🔬 2. Code Sentry (Code Review & Architecture Checklist)

{report_data["sentry"]["details"]}

---

## 🔍 3. RCA Oracle (Bug Root Cause Analysis)

{report_data["rca"]["details"]}

---
_Report generated automatically by CGI AY Consolidated Quality Tool._
"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(consolidated_md, encoding="utf-8")
    log_success(f"Consolidated report generated at: {output_path} -> {unified_status}")
    return is_blocked


def main():
    output_path = pathlib.Path(".gemini/reviews/AY_consolidated_report.md")
    args = sys.argv[1:]
    if "--output" in args:
        try:
            idx = args.index("--output")
            output_path = pathlib.Path(args[idx + 1])
        except (ValueError, IndexError):
            log_error("Invalid --output argument path specified.")
            sys.exit(1)

    is_blocked = generate_consolidated_report(output_path)
    if "--check" in args and is_blocked:
        log_error("Quality Gate Failed: Consolidated status is BLOCKED (🔴)!")
        sys.exit(1)


if __name__ == "__main__":
    main()
