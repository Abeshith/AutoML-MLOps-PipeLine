# 🛡️ AY — Code Sentry Review Checklist

| Platform Metadata | Review Details |
| :--- | :--- |
| **AY Branch** | `<BRANCH_NAME>` |
| **Base PR Target** | `<develop / main / master>` |
| **Commit Target** | `<short_sha> — <commit_subject>` |
| **Developer / Author** | `<commit_author>` |
| **Review Date** | `<YYYY-MM-DD>` |

---

## 📊 Status Reference Legend

| Color | Indicator | Meaning |
| :---: | :--- | :--- |
| 🔴 | **Critical** | Major defect, security risk, or regression — must fix before merge |
| 🟡 | **Important** | Structural, performance, WCAG, or typing concern — highly recommended to fix |
| 🟢 | **Approved** | Clean implementation or nice-to-have optimization |
| 🔵 | **Info** | Technical or architectural documentation context |

---

## 📂 Impact Matrix

| Affected File Path | Status | +/- Lines | Layer | Priority |
| :--- | :---: | :---: | :--- | :--- |
| `<path>` | `Modified` | `+X / -Y` | `<Layer>` | `🔴 Critical Action` \| `🟡 Important Action` \| `🟢 Nice-to-Have` \| `▫️ Approved (No Action)` |

*Total files changed:* `<N>`  
*Business Core Intent:* `<Brief summary>`

---

## 🔍 Detailed Component Code Inspections

### 📄 File: `<path>`

#### 🔴 Critical Issues
_Omit this subsection if zero critical issues exist in this file._
- **Issue (Line `<Line>`):** `<Detailed description>`
  * **Architectural Rule/Linter Alignment:** `<Rule>`
  * **Remediation Refactoring:**
    ##### ❌ BEFORE (Failing Code)
    ```typescript
    // Failing code
    ```
    ##### 🟢 AFTER (Calibrated Code)
    ```typescript
    // Corrected code snippet
    ```

#### 🟡 Important Improvements
_Omit this subsection if zero important issues exist in this file._
- **Issue (Line `<Line>`):** `<Detailed description>`
  * **Architectural Rule/Linter Alignment:** `<Rule>`
  * **Remediation Refactoring:**
    ##### ❌ BEFORE (Current Code)
    ```typescript
    // Current code
    ```
    ##### 🟢 AFTER (Calibrated Code)
    ```typescript
    // Corrected code snippet
    ```

#### 🟢 Low-Risk & Stylistic Suggestions
- **Suggestion (Line `<Line>`):** `<Brief optimization or None>`

---

## 📊 Architectural Scorecard

| Assessment Dimension | Score | Reasoning & Context |
| :--- | :---: | :--- |
| **Content Quality** | `X/10` | `<Concise explanation>` |
| **Architecture & Layering** | `X/10` | `<Concise explanation>` |
| **Concurrency / RxJS / Lock Safety** | `X/10` | `<Concise explanation>` |
| **Security & Accessibility (WCAG 2.2)** | `X/10` | `<Concise explanation>` |
| **Testability & Spec Coverage** | `X/10` | `<Concise explanation>` |

---

## ⚡ Quality Gate Verification *(Include ONLY the detected repository stack's gates)*

* **Compiler / Build Gate (`tsc` / `dotnet build` / `OpenEdge compile` / `py_compile`)**: `🟢 PASS` | `🔴 FAIL (<error details>)`
* **Linter / Style Gate (`ng lint` / `dotnet format` / `ABL lock scan` / `ruff`)**: `🟢 PASS` | `🔴 FAIL (<rules violated>)`
* **Unit Test Gate (`ng test` / `dotnet test` / `ABLUnit` / `pytest`)**: `🟢 PASS` | `🔴 FAIL (<failing tests count>)`
* **Release / Prod Build Gate (`ng build & ng build --prod` / `dotnet build -c Release`)**: `🟢 PASS` | `🔴 FAIL (<error details>)`
* **Coverage Summary**: `<Summary>`

### ⛔ Commit Gate Status: `🟢 PASS` | `🔴 BLOCKED`

---

## 🏁 Final Executive Summary

| Indicator Metric | Status / Value |
| :--- | :--- |
| **Total Files Reviewed** | `<N>` |
| **🔴 Critical Exposures** | `<exact integer count, e.g. 0>` |
| **🟡 Structural Gaps** | `<exact integer count, e.g. 0>` |
| **Overall Quality Score** | `X/10` |
| **Merge Recommendation** | `<Choose ONE: 🟢 ✅ Approve | 🟡 ⚠️ Approve with conditions | 🔴 ❌ Reject>` |
| **Commit Gate** | `<Choose ONE: 🟢 PASS | 🔴 BLOCKED>` |

### 🚀 Top Priority Action Items
1. `<Action 1 or None — Ready to merge>`

`Review completed by AY-code-sentry on <YYYY-MM-DD>`
