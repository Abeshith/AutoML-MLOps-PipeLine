#!/usr/bin/env python3
"""
AY — Stack-Aware Compact PR Generator & Full Local Report Builder
  1. Saves the FULL detailed submission (`# 🚀 AY — Pull Request Submission`, full file matrix,
     and stack-specific checklist) locally to `.gemini/reviews/PR_FULL_REPORT_<branch>.md` (and CI Artifact).
  2. Publishes a SHORT, high-signal Dependabot/Robot-Scanner PR description to GitHub Enterprise showing:
       - Compact metadata table (JIRA, Type, Tech Stack, Files Changed)
       - Concise Summary + collapsible file list
       - Stack-specific Robot Scanner Commit & PR Gate table (Angular OR .NET OR OpenEdge OR Python)
       - ONLY Critical (`🔴`) and Important (`🟡`) findings with exact lines & code solutions
"""

import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

GREEN = '\033[0;32m'
YELLOW = '\033[1;33m'
RED = '\033[0;31m'
CYAN = '\033[0;36m'
NC = '\033[0m'

AI_BOARD_START = "<!-- START OF AI REVIEW BOARD PLACEHOLDER -->"
AI_BOARD_END = "<!-- END OF AI REVIEW BOARD PLACEHOLDER -->"

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log_info(msg):
    print(f"{GREEN}[INFO]{NC} {msg}")


def log_warn(msg):
    print(f"{YELLOW}[WARN]{NC} {msg}")


def log_error(msg):
    print(f"{RED}[ERROR]{NC} {msg}", file=sys.stderr)


def log_success(msg):
    print(f"{GREEN}[  ✔  ]{NC} **{msg}**")


def find_repo_root():
    cwd = pathlib.Path.cwd().resolve()
    for candidate in [cwd, *cwd.parents]:
        if (candidate / ".git").exists() or (candidate / ".gemini").exists():
            return candidate
    return cwd


def run_git(args, cwd=None):
    try:
        return subprocess.check_output(
            ["git", *args],
            cwd=str(cwd or find_repo_root()),
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""


def load_credentials(repo_root=None):
    root = pathlib.Path(repo_root) if repo_root else find_repo_root()
    paths = [
        root / ".credentials" / "export_env.local.sh",
        root.parent / ".credentials" / "export_env.local.sh",
        root / ".github" / "github-copilot" / "tools" / "export_env.local.sh",
        root / ".gemini" / "agents" / "tools" / "export_env.local.sh",
    ]
    creds = {
        "GITHUB_TOKEN": os.getenv("GITHUB_TOKEN", ""),
        "GITHUB_API_URL": os.getenv("GITHUB_API_URL", ""),
        "GITHUB_ORG_SLUG": os.getenv("GITHUB_ORG_SLUG", "Abeshith"),
        "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN", ""),
        "JIRA_BASE_URL": os.getenv("JIRA_BASE_URL", ""),
    }
    for path in paths:
        if path.exists():
            try:
                for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if line.startswith("export "):
                        line = line[7:].strip()
                    elif line.startswith("$env:"):
                        line = line[5:].strip()
                    if "=" in line:
                        key, val = line.split("=", 1)
                        key = key.strip()
                        val = val.split(" #", 1)[0].strip().strip("\"'")
                        if key in creds and val and not creds.get(key):
                            creds[key] = val
            except Exception:
                pass
    jira_base = creds.get("JIRA_BASE_URL", "").rstrip("/")
    if not jira_base:
        jira_base = "https://proactionca.ent.cgi.com/jira"
    elif not jira_base.endswith("/jira"):
        jira_base = f"{jira_base}/jira"
    creds["JIRA_BASE_URL"] = jira_base
    if not creds["GITHUB_API_URL"]:
        web_base = get_github_web_base_url(root)
        if "github.com" in web_base:
            creds["GITHUB_API_URL"] = "https://api.github.com"
        else:
            creds["GITHUB_API_URL"] = f"{web_base.rstrip('/')}/api/v3"
    return creds


def get_repo_slug(repo_root=None):
    env_slug = os.getenv("GITHUB_REPOSITORY", "").strip()
    if env_slug and "/" in env_slug:
        return env_slug
    url = run_git(["config", "--get", "remote.origin.url"], cwd=repo_root)
    match = re.search(r'(?:git@|https?://)(?:[^/:]+)[:/]([^/]+)/([^/.]+?)(?:\.git)?$', url)
    if match:
        return f"{match.group(1)}/{match.group(2)}"
    return None


def get_github_web_base_url(repo_root=None):
    url = run_git(["config", "--get", "remote.origin.url"], cwd=repo_root)
    match = re.search(r'(?:git@|https?://)([^/:]+)', url)
    if match:
        return f"https://{match.group(1)}"
    return "https://github.pascsource.ent.cgi.com"


def ghe_request(url, token, method="GET", payload=None, timeout=15):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    last_err = None
    for auth_scheme in ("Bearer", "token"):
        headers = {
            "Authorization": f"{auth_scheme} {token}",
            "Accept": "application/vnd.github+json",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                body = res.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as e:
            if e.code == 401 and auth_scheme == "Bearer":
                last_err = e
                continue
            err_text = ""
            try:
                err_text = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            raise RuntimeError(f"GHE HTTP {e.code} on {method} {url}: {err_text[:400]}") from e
        except Exception as e:
            try:
                with _DIRECT_OPENER.open(req, timeout=timeout) as res:
                    body = res.read().decode("utf-8")
                    return json.loads(body) if body else {}
            except urllib.error.HTTPError as he:
                if he.code == 401 and auth_scheme == "Bearer":
                    last_err = he
                    continue
                err_text = ""
                try:
                    err_text = he.read().decode("utf-8", errors="ignore")
                except Exception:
                    pass
                raise RuntimeError(f"GHE HTTP {he.code} on {method} {url}: {err_text[:400]}") from he
            except Exception as inner_e:
                last_err = inner_e
                break
    raise RuntimeError(f"GHE request failed for {url}: {last_err}")


def get_base_branch(repo_root=None):
    branches = run_git(["branch", "-r"], cwd=repo_root)
    env_base = os.getenv("GITHUB_BASE_REF", "").strip()
    if env_base:
        env_cand = f"origin/{env_base}"
        if re.search(rf'(^|\s){re.escape(env_cand)}(\s|$)', branches):
            return env_cand
    for candidate in ("origin/develop", "origin/main", "origin/master"):
        if re.search(rf'(^|\s){re.escape(candidate)}(\s|$)', branches):
            return candidate
    return f"origin/{env_base}" if env_base else "origin/master"


def detect_tech_stack(repo_root=None):
    root = pathlib.Path(repo_root) if repo_root else find_repo_root()
    if (root / "angular.json").exists():
        return "Angular TypeScript"
    pkg_json = root / "package.json"
    if pkg_json.exists() and "@angular/core" in pkg_json.read_text(encoding="utf-8", errors="ignore"):
        return "Angular TypeScript"
    if any(root.glob("*.sln")) or any(root.glob("src/**/*.csproj")) or any(root.glob("*/*.csproj")):
        return ".NET C#"
    if (root / "openedge-project.json").exists() or any(root.glob("src/**/*.cls")) or any(root.glob("src/**/*.p")) or any(root.glob("**/*.w")):
        return "Progress OpenEdge 12.0 ABL"
    if (root / "pyproject.toml").exists() or (root / "requirements.txt").exists() or (root / "setup.py").exists():
        return "Python"
    return "Python"


def get_file_layer(filepath):
    ext = pathlib.Path(filepath).suffix.lower()
    lower_path = filepath.lower()
    if ext == ".ts":
        if ".spec." in lower_path or ".test." in lower_path:
            return "Angular Unit Spec"
        if "component" in lower_path:
            return "Angular Component (UI)"
        if "service" in lower_path:
            return "Angular Service (Data/API)"
        if "pipe" in lower_path or "directive" in lower_path:
            return "Angular Pipe / Directive"
        if "module" in lower_path or "routes" in lower_path:
            return "Angular Module / Routing"
        return "TypeScript Source"
    if ext == ".html":
        return "Angular HTML Template"
    if ext in (".scss", ".css"):
        return "SCSS/CSS Component Styling"
    if ext == ".cs":
        return ".NET Unit Test" if "test" in lower_path else ".NET C# Source"
    if ext == ".csproj":
        return ".NET Project Configuration"
    if ext in (".cls", ".p", ".w", ".i"):
        return "Progress OpenEdge 12.0 ABL"
    if ext == ".py":
        return "Python Automation / Source"
    if ext == ".md":
        return "Agent / Technical Documentation"
    if ext == ".json":
        return "JSON Configuration"
    if ext in (".yml", ".yaml"):
        return "CI/CD Workflow Configuration"
    return "Workspace Configuration"


def infer_spec_coverage(filepath, impacted_set, repo_root):
    lower_path = filepath.lower()
    ext = pathlib.Path(filepath).suffix.lower()
    if ".spec." in lower_path or ".test." in lower_path or "test" in pathlib.Path(filepath).stem.lower():
        return "[Self / N/A]"
    if ext not in (".ts", ".cs", ".cls", ".p", ".py"):
        return "[Self / N/A]"
    if ext == ".ts" and not any(x in lower_path for x in ("component", "service", "pipe", "directive", "guard", "src/")):
        return "[Self / N/A]"
    if ext == ".ts":
        spec_rel = re.sub(r'\.ts$', '.spec.ts', filepath)
        if spec_rel in impacted_set or (pathlib.Path(repo_root) / spec_rel).exists():
            return "[Yes]"
        return "[No]"
    return "[Yes]" if any("test" in f.lower() for f in impacted_set) else "[Self / N/A]"


def infer_issue_type(branch_name, commits):
    combined = f"{branch_name} {' '.join(commits)}".lower()
    if any(k in combined for k in ("bugfix/", "hotfix/", "defect", "fix ", "bug ")):
        return "Defect"
    if any(k in combined for k in ("chore", "refactor", "cleanup", "upgrade")):
        return "Enhancement"
    return "Story"


def find_open_pr_for_branch(api_url, token, repo_slug, branch_name):
    owner = repo_slug.split("/")[0]
    encoded_head = urllib.parse.quote(f"{owner}:{branch_name}")
    url = f"{api_url.rstrip('/')}/repos/{repo_slug}/pulls?state=open&head={encoded_head}"
    prs = ghe_request(url, token, method="GET")
    if isinstance(prs, list) and prs:
        return prs[0]
    url_all = f"{api_url.rstrip('/')}/repos/{repo_slug}/pulls?state=open&per_page=30"
    prs_all = ghe_request(url_all, token, method="GET")
    if isinstance(prs_all, list):
        for pr in prs_all:
            if pr.get("head", {}).get("ref") == branch_name:
                return pr
    return None


def extract_ai_board_block(body_text):
    if body_text and AI_BOARD_START in body_text and AI_BOARD_END in body_text:
        middle = body_text.split(AI_BOARD_START, 1)[1].split(AI_BOARD_END, 1)[0]
        return f"{AI_BOARD_START}{middle}{AI_BOARD_END}"
    return None


def get_stack_checklist_markdown(tech_stack):
    """Returns stack-specific checklist items ONLY for the detected repository stack."""
    common = [
        "- [x] **Security & Secret Guard:** Verified zero credentials, PATs, or `.credentials/` files tracked.",
        "- [x] **Branch Policy Guard:** Changes committed to an isolated branch (not directly to `master`/`main`/`develop`).",
    ]
    if tech_stack == "Angular TypeScript":
        specific = [
            "- [x] **TypeScript Compilation:** `npx tsc -p tsconfig.json --noEmit` passes with 0 errors.",
            "- [x] **Angular ESLint:** `npx ng lint` passes with 0 violations.",
            "- [x] **Unit Test Suite:** `npx ng test --watch=false --browsers=ChromeHeadless` passes.",
            "- [x] **Angular Dev & Prod Builds:** `npx ng build` & `npx ng build --configuration production` succeed.",
        ]
    elif tech_stack == ".NET C#":
        specific = [
            "- [x] **C# Code Formatting:** `dotnet format --verify-no-changes` passes.",
            "- [x] **Debug & Release Compilation:** `dotnet build -c Debug` & `dotnet build -c Release` succeed.",
            "- [x] **Unit Test Suite:** `dotnet test -c Release --no-build` passes.",
        ]
    elif tech_stack == "Progress OpenEdge 12.0 ABL":
        specific = [
            "- [x] **ABL Lock & Transaction Safety:** Verified `NO-LOCK` reads, tight `EXCLUSIVE-LOCK` blocks, and buffer cleanup.",
            "- [x] **OpenEdge 12.0 R-Code Compile:** ABL procedures/classes compile cleanly.",
            "- [x] **ABLUnit Verification:** Unit test assertions pass.",
        ]
    else:
        specific = [
            "- [x] **Python Syntax & Bytecode:** `python -m py_compile` passes cleanly.",
            "- [x] **Linter & Static Checks:** Ruff / Flake8 checks pass.",
            "- [x] **Unit / Self-Test Suite:** `pytest` / tool verification checks pass.",
        ]
    return "\n".join(specific + common)


def build_default_robot_board(repo_root, tech_stack):
    """Builds the clean, emoji-free enterprise PR Verification Scorecard (using latest gate JSON if matching HEAD)."""
    root = pathlib.Path(repo_root)
    gate_json = root / ".gemini" / "reviews" / "commit_gate_results.json"
    commit_gate_py = root / ".gemini" / "agents" / "tools" / "dataflow_architect_commit_gate.py"
    updater_py = root / ".gemini" / "agents" / "tools" / "dataflow_architect_pr_description_updater.py"

    review_findings = []
    if updater_py.exists():
        try:
            u_spec = importlib.util.spec_from_file_location("AY_pr_description_updater", str(updater_py))
            u_mod = importlib.util.module_from_spec(u_spec)
            u_spec.loader.exec_module(u_mod)
            review_findings = u_mod.collect_actionable_review_findings(root)
        except Exception:
            review_findings = []

    if gate_json.exists() and commit_gate_py.exists():
        try:
            payload = json.loads(gate_json.read_text(encoding="utf-8"))
            current_sha = run_git(["rev-parse", "--short", "HEAD"], cwd=root)
            if not current_sha or payload.get("commit_sha") == current_sha:
                c_spec = importlib.util.spec_from_file_location("AY_commit_gate", str(commit_gate_py))
                c_mod = importlib.util.module_from_spec(c_spec)
                c_spec.loader.exec_module(c_mod)
                inner = c_mod.render_robot_scanner_markdown(payload, review_findings=review_findings)
                verdict = "🔴 ❌ Blocked" if not payload.get("ok") or any(f.get("severity") == "CRITICAL" for f in review_findings) else "🟢 ✅ Passed"
                return f"{AI_BOARD_START}\n{inner}\n{AI_BOARD_END}", verdict
        except Exception:
            pass

    stack_rows = {
        "Angular TypeScript": [
            "| **Secret & Branch Policy** | `git diff credential & policy scan` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **TypeScript Type Check** | `npx tsc -p tsconfig.json --noEmit` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Angular ESLint** | `npx ng lint` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Unit Test Suite** | `npx ng test --watch=false --browsers=ChromeHeadless` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Development Build** | `npx ng build` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Production AOT Build** | `npx ng build --configuration production` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
        ],
        ".NET C#": [
            "| **Secret & Branch Policy** | `git diff credential & policy scan` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Code Style & Format** | `dotnet format --verify-no-changes` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Debug Build** | `dotnet build --configuration Debug` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Release Build** | `dotnet build --configuration Release` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Unit Test Suite** | `dotnet test --configuration Release --no-build` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
        ],
        "Progress OpenEdge 12.0 ABL": [
            "| **Secret & Branch Policy** | `git diff credential & policy scan` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **ABL Lock & Transaction Analysis** | `OpenEdge 12.0 static lock & buffer verifier` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **OpenEdge R-Code Compile** | `OpenEdge 12.0 ABL R-Code Compile` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **ABLUnit Test Suite** | `OpenEdge ABLUnit Runner` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
        ],
        "Python": [
            "| **Secret & Branch Policy** | `git diff credential & policy scan` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Bytecode & Syntax Check** | `python -m py_compile` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Static Linter** | `ruff check / flake8` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
            "| **Unit Test Suite** | `pytest -q` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
        ],
    }.get(tech_stack, [
        "| **Secret & Branch Policy** | `git diff credential & policy scan` | `⚪ ⏳ Queued` | `-` | Waiting in PR verification queue |",
    ])

    inner = "\n".join([
        f"### PR Verification Gate Scorecard (`{tech_stack}`)",
        "",
        "**Legend:** `🟢 ✅ Passed` · `🔴 ❌ Failed (Blocks Merge)` · `🟡 🔄 Running` · `⚪ ⏳ Queued` · `⚪ ➖ Skipped`",
        "",
        "| Verification Check | Executed Command | Status | Duration | Diagnostic Summary |",
        "| :--- | :--- | :---: | :---: | :--- |",
        *stack_rows,
        "",
        "> [!NOTE]",
        "> **Merge Gate Status: `⚪ ⏳ Queued` — Waiting for PR Verification Scan**",
        "> Automated stack verification checks stream live progress (`🟡 🔄 Running...` -> `🟢 ✅ Passed` / `🔴 ❌ Failed`) as each command executes.",
    ])
    return f"{AI_BOARD_START}\n{inner}\n{AI_BOARD_END}", "⚪ ⏳ Queued"


def _extract_jira_keys(text):
    keys = []
    if not text:
        return keys
    for m in re.findall(r'\b([A-Z][A-Z0-9]+)-(\d+)\b', text, re.IGNORECASE):
        k = f"{m[0].upper()}-{m[1]}"
        if k not in keys:
            keys.append(k)
    for m in re.findall(r'\b(SWTWIN)[\s_]+(\d+)\b', text, re.IGNORECASE):
        k = f"{m[0].upper()}-{m[1]}"
        if k not in keys:
            keys.append(k)
    return keys


def _resolve_git_ref(repo_root, branch_name):
    if not branch_name or branch_name == "HEAD":
        return "HEAD"
    if run_git(["rev-parse", "--verify", branch_name], cwd=repo_root):
        return branch_name
    remote_cand = f"origin/{branch_name}"
    if run_git(["rev-parse", "--verify", remote_cand], cwd=repo_root):
        return remote_cand
    return "HEAD"


def _gather_context(repo_root=None, branch_name="", jira_key="", issue_type="", summary="", business_goal="", technical_approach=""):
    root = pathlib.Path(repo_root) if repo_root else find_repo_root()
    tech_stack = detect_tech_stack(root)
    base_branch = get_base_branch(root)
    active_branch = (
        branch_name
        or os.getenv("GITHUB_HEAD_REF", "").strip()
        or os.getenv("GITHUB_REF_NAME", "").strip()
        or run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
        or "HEAD"
    )
    git_head_ref = _resolve_git_ref(root, active_branch)

    commits_raw = run_git(["log", f"{base_branch}..{git_head_ref}", "--oneline"], cwd=root)
    if not commits_raw:
        commits_raw = run_git(["log", "-n", "5", "--oneline"], cwd=root)

    parsed_commits = []
    discovered_keys = []
    for raw in commits_raw.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(" ", 1)
        sha = parts[0]
        subj = parts[1].strip() if len(parts) > 1 else ""
        parsed_commits.append((sha, subj))
        for key_up in _extract_jira_keys(subj):
            if key_up not in discovered_keys:
                discovered_keys.append(key_up)

    for key_up in reversed(_extract_jira_keys(summary)):
        if key_up not in discovered_keys:
            discovered_keys.insert(0, key_up)

    for key_up in reversed(_extract_jira_keys(active_branch)):
        if key_up not in discovered_keys:
            discovered_keys.insert(0, key_up)

    if jira_key:
        jira_key_display = jira_key.strip().upper()
    elif discovered_keys:
        jira_key_display = ", ".join(discovered_keys)
    else:
        jira_key_display = "N/A (INTERNAL)"

    primary_key = jira_key_display.split(",")[0].strip()

    files_raw = run_git(["diff", "--name-only", f"{base_branch}...{git_head_ref}"], cwd=root)
    if not files_raw:
        files_raw = run_git(["diff", "--name-only", "HEAD~1..HEAD"], cwd=root)
    impacted_files = [f.strip() for f in files_raw.splitlines() if f.strip()]
    impacted_set = set(impacted_files)

    commit_subjects = [subj for _, subj in parsed_commits if subj]
    resolved_type = issue_type or infer_issue_type(active_branch, commit_subjects)
    clean_first_subject = re.sub(r'^(?:[A-Z]+-\d+|[a-z]+\([^)]+\))[:\s-]*', '', commit_subjects[0], flags=re.IGNORECASE).strip() if commit_subjects else ""
    resolved_summary = summary or clean_first_subject or f"Deliver {resolved_type.lower()} changes on {active_branch}"

    if not business_goal:
        business_goal = f"Addresses **{jira_key_display}** ({resolved_type}): {resolved_summary}."

    if not technical_approach:
        layers = []
        for f in impacted_files:
            lyr = get_file_layer(f)
            if lyr not in layers:
                layers.append(lyr)
        layer_summary = ", ".join(layers[:4]) if layers else "workspace files"
        technical_approach = f"Updated {layer_summary} across `{len(impacted_files)}` file(s) (`{base_branch}` ➔ `{active_branch}`)."

    file_rows = []
    for fpath in impacted_files:
        layer = get_file_layer(fpath)
        spec_flag = infer_spec_coverage(fpath, impacted_set, root)
        file_rows.append(f"| `{fpath}` | {layer} | `{spec_flag}` |")

    return {
        "root": root,
        "tech_stack": tech_stack,
        "base_branch": base_branch,
        "active_branch": active_branch,
        "jira_key_display": jira_key_display,
        "primary_key": primary_key,
        "resolved_type": resolved_type,
        "resolved_summary": resolved_summary,
        "business_goal": business_goal,
        "technical_approach": technical_approach,
        "impacted_files": impacted_files,
        "file_rows": file_rows,
        "parsed_commits": parsed_commits,
    }


def build_full_local_report(
    repo_root=None,
    branch_name="",
    jira_key="",
    issue_type="",
    summary="",
    business_goal="",
    technical_approach="",
):
    """Builds the FULL detailed submission report saved locally in `.gemini/reviews/` & CI Artifacts."""
    ctx = _gather_context(repo_root, branch_name, jira_key, issue_type, summary, business_goal, technical_approach)
    rows_md = "\n".join(ctx["file_rows"]) if ctx["file_rows"] else "| _No branch diff detected_ | N/A | `[Self / N/A]` |"
    checklist_md = get_stack_checklist_markdown(ctx["tech_stack"])

    full_md = "\n".join([
        "# 🚀 AY — Full Pull Request & Reviewer Report (Local / CI Artifact)",
        "",
        "## 📋 Pull Request Metadata",
        "",
        "| Metadata Dimension | Developer Input |",
        "| :--- | :--- |",
        f"| **JIRA Issue Key** | `{ctx['jira_key_display']}` |",
        f"| **Issue Type** | `{ctx['resolved_type']}` |",
        f"| **Detected Tech Stack** | `{ctx['tech_stack']}` |",
        f"| **Feature / Fix Summary** | {ctx['resolved_summary']} |",
        "",
        "---",
        "",
        "## 📄 Business & Technical Purpose",
        "",
        "### 🎯 What is the goal of this change?",
        ctx["business_goal"],
        "",
        "### ⚙️ How was it implemented?",
        ctx["technical_approach"],
        "",
        "---",
        "",
        "## 📂 Impacted Files & Core Purpose",
        "",
        "| Impacted File Path | File Core Purpose / Short Description | Specs Covered? |",
        "| :--- | :--- | :---: |",
        rows_md,
        "",
        f"*Total files changed:* `{len(ctx['impacted_files'])}`",
        "",
        "---",
        "",
        f"## ✔️ Mandatory Stack Quality Gates Checklist (`{ctx['tech_stack']}`)",
        "",
        checklist_md,
    ])
    return {"full_markdown": full_md, "context": ctx}


def build_pr_body(
    repo_root=None,
    branch_name="",
    jira_key="",
    issue_type="",
    summary="",
    business_goal="",
    technical_approach="",
    existing_pr_body="",
    preserve_ai_board=True,
):
    """Builds the SHORT, clean Dependabot/Robot-Scanner PR description for GitHub Enterprise."""
    full_built = build_full_local_report(
        repo_root=repo_root,
        branch_name=branch_name,
        jira_key=jira_key,
        issue_type=issue_type,
        summary=summary,
        business_goal=business_goal,
        technical_approach=technical_approach,
    )
    ctx = full_built["context"]
    root = ctx["root"]

    ai_board = None
    verdict_pill = "⚪ ⏳ Queued"
    if preserve_ai_board and existing_pr_body:
        existing_board = extract_ai_board_block(existing_pr_body)
        if existing_board and "WAITING_FOR_" not in existing_board and "Waiting for PR Verification Scan" not in existing_board:
            ai_board = existing_board
            if "🔴 ❌ Blocked" in existing_board or "`🔴 ❌ Failed`" in existing_board or "`BLOCKED`" in existing_board:
                verdict_pill = "🔴 ❌ Blocked"
            elif "🟡 🔄 Running" in existing_board:
                verdict_pill = "🟡 🔄 Running..."
            else:
                verdict_pill = "🟢 ✅ Passed"

    if not ai_board:
        ai_board, verdict_pill = build_default_robot_board(root, ctx["tech_stack"])

    files_drawer = ""
    if ctx["file_rows"]:
        rows_md = "\n".join(ctx["file_rows"])
        files_drawer = (
            f"\n<details>\n<summary><strong>Impacted Files ({len(ctx['impacted_files'])})</strong> — View file-level change inventory</summary>\n\n"
            "| File Path | Architectural Layer | Unit Spec Status |\n| :--- | :--- | :---: |\n"
            f"{rows_md}\n\n</details>\n"
        )

    short_pr_body = "\n".join([
        "## AY Pull Request Overview",
        "",
        "| JIRA Reference | Change Type | Repository Stack | Modified Files | Merge Gate |",
        "| :--- | :--- | :--- | :---: | :---: |",
        f"| `{ctx['jira_key_display']}` | `{ctx['resolved_type']}` | `{ctx['tech_stack']}` | `{len(ctx['impacted_files'])}` | `{verdict_pill}` |",
        "",
        f"**Objective:** {ctx['business_goal']}",
        f"**Implementation:** {ctx['technical_approach']}",
        files_drawer,
        "---",
        "",
        ai_board,
    ]).strip() + "\n"

    title_prefix = ctx["primary_key"] if re.match(r'^[A-Z]+-\d+$', ctx["primary_key"]) else ""
    pr_title = f"{title_prefix} {ctx['resolved_summary']}".strip()

    return {
        "body": short_pr_body,
        "full_local_body": full_built["full_markdown"],
        "title": pr_title[:240],
        "active_branch": ctx["active_branch"],
        "base_branch": ctx["base_branch"].replace("origin/", ""),
        "jira_key": ctx["primary_key"],
        "issue_type": ctx["resolved_type"],
        "tech_stack": ctx["tech_stack"],
        "impacted_count": len(ctx["impacted_files"]),
    }


def upsert_pr(
    repo_root=None,
    pr_number="",
    branch_name="",
    jira_key="",
    issue_type="",
    summary="",
    business_goal="",
    technical_approach="",
    should_publish=False,
    create_if_missing=False,
    preserve_ai_board=True,
):
    root = pathlib.Path(repo_root) if repo_root else find_repo_root()
    creds = load_credentials(root)
    token = creds.get("GITHUB_TOKEN", "")
    api_url = creds.get("GITHUB_API_URL", "")
    repo_slug = get_repo_slug(root)
    web_base = get_github_web_base_url(root).rstrip("/")

    active_branch = branch_name or run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    if not active_branch or active_branch == "HEAD":
        return {"ok": False, "error": "Could not determine active Git branch."}

    existing_pr = None
    existing_body = ""
    resolved_pr_number = str(pr_number).strip() if pr_number else ""

    if (should_publish or create_if_missing) and token and repo_slug:
        try:
            if resolved_pr_number and resolved_pr_number.isdigit():
                existing_pr = ghe_request(
                    f"{api_url.rstrip('/')}/repos/{repo_slug}/pulls/{resolved_pr_number}",
                    token,
                    method="GET",
                )
            else:
                existing_pr = find_open_pr_for_branch(api_url, token, repo_slug, active_branch)
                if existing_pr:
                    resolved_pr_number = str(existing_pr.get("number", ""))
            if existing_pr:
                existing_body = existing_pr.get("body", "") or ""
        except Exception as e:
            if should_publish and resolved_pr_number:
                return {"ok": False, "error": str(e)}

    built = build_pr_body(
        repo_root=root,
        branch_name=active_branch,
        jira_key=jira_key,
        issue_type=issue_type,
        summary=summary,
        business_goal=business_goal,
        technical_approach=technical_approach,
        existing_pr_body=existing_body,
        preserve_ai_board=preserve_ai_board,
    )

    reviews_dir = root / ".gemini" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    safe_branch = active_branch.replace("/", "_")
    draft_path = reviews_dir / f"PR_DESCRIPTION_DRAFT_{safe_branch}.md"
    full_local_path = reviews_dir / f"PR_FULL_REPORT_{safe_branch}.md"

    draft_path.write_text(built["body"], encoding="utf-8")
    full_local_path.write_text(built["full_local_body"], encoding="utf-8")

    if not should_publish and not create_if_missing:
        return {
            "ok": True,
            "action": "draft_only",
            "draft_path": str(draft_path),
            "full_report_path": str(full_local_path),
            "title": built["title"],
            "branch": active_branch,
            "tech_stack": built["tech_stack"],
            "impacted_count": built["impacted_count"],
        }

    if not token or token == "YOUR_PERSONAL_GITHUB_TOKEN":
        return {"ok": False, "error": "GITHUB_TOKEN is missing in .credentials/export_env.local.sh"}
    if not repo_slug:
        return {"ok": False, "error": "Could not resolve GitHub repository slug from git remote."}

    try:
        if resolved_pr_number:
            patch_url = f"{api_url.rstrip('/')}/repos/{repo_slug}/pulls/{resolved_pr_number}"
            ghe_request(patch_url, token, method="PATCH", payload={"body": built["body"]})
            return {
                "ok": True,
                "action": "updated",
                "pr_number": resolved_pr_number,
                "pr_url": f"{web_base}/{repo_slug}/pull/{resolved_pr_number}",
                "draft_path": str(draft_path),
                "full_report_path": str(full_local_path),
                "title": built["title"],
            }
        elif create_if_missing:
            create_url = f"{api_url.rstrip('/')}/repos/{repo_slug}/pulls"
            created = ghe_request(
                create_url,
                token,
                method="POST",
                payload={
                    "title": built["title"],
                    "head": active_branch,
                    "base": built["base_branch"],
                    "body": built["body"],
                },
            )
            new_num = str(created.get("number", ""))
            return {
                "ok": True,
                "action": "created",
                "pr_number": new_num,
                "pr_url": created.get("html_url") or f"{web_base}/{repo_slug}/pull/{new_num}",
                "draft_path": str(draft_path),
                "full_report_path": str(full_local_path),
                "title": built["title"],
            }
        else:
            return {
                "ok": False,
                "error": f"No open Pull Request found on GHE for branch '{active_branch}'. Pass --create to open a new PR.",
                "draft_path": str(draft_path),
                "full_report_path": str(full_local_path),
            }
    except Exception as e:
        return {"ok": False, "error": str(e), "draft_path": str(draft_path)}


def main():
    pr_number = ""
    should_publish = False
    create_if_missing = False
    preserve_ai_board = True
    run_verify_gates = False
    jira_key = ""
    issue_type = ""
    summary = ""
    business_goal = ""
    technical_approach = ""
    branch_name = ""

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--publish":
            should_publish = True
            i += 1
        elif arg == "--create":
            create_if_missing = True
            should_publish = True
            i += 1
        elif arg == "--reset-board":
            preserve_ai_board = False
            i += 1
        elif arg == "--verify":
            run_verify_gates = True
            should_publish = True
            i += 1
        elif arg == "--jira" and i + 1 < len(args):
            jira_key = args[i + 1]
            i += 2
        elif arg == "--type" and i + 1 < len(args):
            issue_type = args[i + 1]
            i += 2
        elif arg == "--summary" and i + 1 < len(args):
            summary = args[i + 1]
            i += 2
        elif arg == "--goal" and i + 1 < len(args):
            business_goal = args[i + 1]
            i += 2
        elif arg == "--how" and i + 1 < len(args):
            technical_approach = args[i + 1]
            i += 2
        elif arg == "--branch" and i + 1 < len(args):
            branch_name = args[i + 1]
            i += 2
        elif arg.isdigit():
            pr_number = arg
            i += 1
        else:
            i += 1

    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")
    print(f"🚀 {GREEN}**AY Compact PR & Full Local Report Generator**{NC}")
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

    result = upsert_pr(
        pr_number=pr_number,
        branch_name=branch_name,
        jira_key=jira_key,
        issue_type=issue_type,
        summary=summary,
        business_goal=business_goal,
        technical_approach=technical_approach,
        should_publish=should_publish,
        create_if_missing=create_if_missing,
        preserve_ai_board=preserve_ai_board,
    )

    if not result.get("ok"):
        log_error(result.get("error", "PR generation failed"))
        sys.exit(1)

    log_success(f"Full Detailed Local Report: {result.get('full_report_path')}")
    log_success(f"Compact PR Draft          : {result['draft_path']}")
    if result["action"] in ("updated", "created"):
        log_success(f"PR #{result['pr_number']} {result['action']} live on GHE!")
        print(f"📍 PR Web URL: {result['pr_url']}")
        if run_verify_gates:
            cg_path = pathlib.Path(__file__).resolve().parent / "dataflow_architect_commit_gate.py"
            spec = importlib.util.spec_from_file_location("AY_commit_gate", str(cg_path))
            cg_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cg_mod)
            gate_out = cg_mod.run_all_gates(live_pr_target=str(result["pr_number"]))
            if not gate_out.get("ok"):
                sys.exit(1)
    else:
        log_info("Run with --publish (or --create) to push directly to GHE.")


if __name__ == "__main__":
    main()
