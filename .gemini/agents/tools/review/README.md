# 🛡️ AY — Unified Quality & Diagnosis Reviewer Report Tool

This tool is part of the CGI AY DevOps Engineering Assistant toolkit. It is designed to run locally on developer environments to aggregate the output from the three specialized AY Gemini agents into a single, high-signal, executive-ready consolidated report.

## 👥 Integrated Agents

This tool consolidates outputs from:
1. **🛡️ @AY-acceptance-sentinel** — JIRA Requirement Coverage Auditor
2. **🔬 @AY-code-sentry** — Angular & TypeScript PR Code Quality
3. **🔍 @AY-rca-oracle** — JIRA Defect Root Cause Analysis

---

## 🚀 How to Run

After running one or more of the AY Gemini agents, execute the generator script using Python:

```bash
python .gemini/agents/tools/review/reviewer_report.py
```

### Options

You can specify a custom output destination for the consolidated report using the `--output` flag:

```bash
python .gemini/agents/tools/review/reviewer_report.py --output .gemini/reviews/custom_report_name.md
```

---

## 📁 Output & Source Control Policy

- **The Generator Script & Documentation** (`.gemini/agents/tools/review/`) are part of the team repository and are committed to the origin repository to allow all developers to run reports.
- **The Generated Report Outputs** (e.g. `.gemini/reviews/*.md` or any report files placed in the review folder) are strictly personal and are **git-ignored** to prevent source control clutter.
