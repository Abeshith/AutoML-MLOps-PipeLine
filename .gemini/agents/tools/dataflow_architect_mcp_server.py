#!/usr/bin/env python3
"""
AY — Zero-Dependency High-Speed Model Context Protocol (MCP) Server (Stdio)
Works identically across Antigravity (`agy` / IDE / 2.0) and Gemini CLI (`gemini`)
on Windows, macOS, and Linux using only the Python 3 standard library.

Exposes 8 deterministic, zero-hallucination tools:
  1. AY_env_status      — Instant tech-stack, branch protection, and credential readiness check
  2. jira_get_issue          — Live JIRA ticket + existing RCA comment fetcher (<300ms)
  3. jira_publish_rca        — Sub-second JIRA RCA publisher (supports PUT update & POST new)
  4. jira_push_stories       — Automated JIRA Story / Defect / Sub-task creator
  5. ba_export_matrix        — UTF-8-BOM CSV/Excel Requirements & Test Matrix exporter
  6. ghe_get_remote_file     — Cross-repository GHE file reader with exact 1-based line numbers
  7. ghe_find_or_upsert_pr   — Full .github/pull_request_template.md generator, PR finder & creator
  8. ghe_publish_pr_review   — Non-destructive AI Review Board publisher + self-assign + reviewers
"""

import base64
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

TOOLS_DIR = pathlib.Path(__file__).resolve().parent


def _load_tool_module(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, str(TOOLS_DIR / filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _find_repo_root():
    cwd = pathlib.Path.cwd().resolve()
    for candidate in [cwd, TOOLS_DIR, *cwd.parents, *TOOLS_DIR.parents]:
        if (candidate / ".git").exists() or (
            (candidate / ".gemini" / "agents" / "tools").exists()
        ):
            return candidate
    return cwd


def _detect_tech_stack(repo_root):
    root = pathlib.Path(repo_root)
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
    if pkg_json.exists():
        return "Node.js / TypeScript"
    return "Python"


def _classify_single_file_tech(file_path):
    ext = pathlib.Path(file_path).suffix.lower()
    mapping = {
        ".cs": ".NET C#",
        ".cls": "Progress OpenEdge 12.0 ABL",
        ".p": "Progress OpenEdge 12.0 ABL",
        ".w": "Progress OpenEdge 12.0 ABL",
        ".i": "Progress OpenEdge 12.0 ABL",
        ".ts": "Angular TypeScript",
        ".html": "Angular HTML Template",
        ".scss": "SCSS Styles",
        ".css": "CSS Styles",
    }
    return mapping.get(ext, f"Source ({ext or 'file'})")


# ---------------------------------------------------------------------------
# Tool Implementations
# ---------------------------------------------------------------------------

def tool_AY_env_status(_args):
    pr_gen = _load_tool_module("AY_pr_generator", "dataflow_architect_pr_generator.py")
    rca_pub = _load_tool_module("AY_rca_publisher", "dataflow_architect_rca_publisher.py")
    root = _find_repo_root()
    creds = rca_pub.load_credentials(root)
    active_branch = pr_gen.run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=root) or "unknown"
    base_branch = pr_gen.get_base_branch(root)
    short_sha = pr_gen.run_git(["rev-parse", "--short", "HEAD"], cwd=root)
    changed_raw = pr_gen.run_git(["status", "--short"], cwd=root)

    jira_tok = creds.get("JIRA_API_TOKEN", "")
    gh_tok = creds.get("GITHUB_TOKEN", "")
    protected = active_branch in ("master", "main", "develop")

    return {
        "ok": True,
        "repo_root": str(root),
        "repo_slug": pr_gen.get_repo_slug(root) or f"{creds.get('GITHUB_ORG_SLUG')}/{root.name}",
        "tech_stack": _detect_tech_stack(root),
        "active_branch": active_branch,
        "is_protected_branch": protected,
        "base_branch": base_branch,
        "head_short_sha": short_sha,
        "jira_token_configured": bool(jira_tok and jira_tok != "YOUR_PERSONAL_JIRA_TOKEN"),
        "github_token_configured": bool(gh_tok and gh_tok != "YOUR_PERSONAL_GITHUB_TOKEN"),
        "jira_base_url": creds.get("JIRA_BASE_URL"),
        "github_api_url": creds.get("GITHUB_API_URL"),
        "github_org_slug": creds.get("GITHUB_ORG_SLUG"),
        "working_tree_summary": changed_raw.splitlines()[:25],
        "ci_mode": os.getenv("CI", "").lower() == "true" or bool(os.getenv("GITHUB_ACTIONS")),
    }


def tool_jira_get_issue(args):
    issue_key = str(args.get("issue_key", "")).strip().upper()
    include_comments = bool(args.get("include_comments", True))
    if not issue_key:
        return {"ok": False, "error": "issue_key is required (e.g., 'SWTWIN-4621')."}

    rca_pub = _load_tool_module("AY_rca_publisher", "dataflow_architect_rca_publisher.py")
    root = _find_repo_root()
    creds = rca_pub.load_credentials(root)
    jira_token = creds.get("JIRA_API_TOKEN", "")
    jira_base = creds.get("JIRA_BASE_URL", "https://proactionca.ent.cgi.com/jira").rstrip("/")
    if not jira_base.endswith("/jira"):
        jira_base = f"{jira_base}/jira"

    if not jira_token or jira_token == "YOUR_PERSONAL_JIRA_TOKEN":
        return {
            "ok": False,
            "error": "JIRA_API_TOKEN is missing in .credentials/export_env.local.sh",
        }

    headers = rca_pub.build_jira_headers(creds)
    fields = "summary,description,issuetype,status,priority,assignee,reporter,parent,customfield_10008,comment"
    url = f"{jira_base}/rest/api/2/issue/{urllib.parse.quote(issue_key)}?fields={fields}"
    req = urllib.request.Request(url, headers=headers, method="GET")

    try:
        with rca_pub.fast_urlopen(req, timeout=15) as res:
            data = json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        return {"ok": False, "error": f"JIRA HTTP {e.code} fetching {issue_key}: {err_body[:400]}"}
    except Exception as e:
        return {"ok": False, "error": f"Failed to reach JIRA for {issue_key}: {e}"}

    f = data.get("fields", {}) or {}
    comments_raw = (f.get("comment") or {}).get("comments", []) if include_comments else []
    rca_comments = []
    recent_comments = []
    for c in comments_raw[-10:]:
        body = c.get("body") or ""
        author = ((c.get("author") or {}).get("displayName")) or ((c.get("author") or {}).get("name")) or "unknown"
        entry = {
            "id": str(c.get("id", "")),
            "author": author,
            "updated": c.get("updated", ""),
            "excerpt": body[:500],
        }
        recent_comments.append(entry)
        if (
            "Technical Bug Root Cause Analysis" in body
            or "AY — RCA Oracle" in body
            or "AY RCA Oracle" in body
        ):
            rca_comments.append({"id": str(c.get("id", "")), "updated": c.get("updated", ""), "body": body})

    return {
        "ok": True,
        "key": data.get("key", issue_key),
        "browse_url": f"{jira_base}/browse/{issue_key}",
        "issuetype": (f.get("issuetype") or {}).get("name", "Unknown"),
        "status": (f.get("status") or {}).get("name", "Unknown"),
        "priority": (f.get("priority") or {}).get("name", "Unknown"),
        "summary": f.get("summary") or "",
        "description": f.get("description") or "",
        "assignee": ((f.get("assignee") or {}).get("displayName")) or None,
        "reporter": ((f.get("reporter") or {}).get("displayName")) or None,
        "parent_or_epic": ((f.get("parent") or {}).get("key")) or f.get("customfield_10008") or None,
        "existing_rca_comment_id": rca_comments[-1]["id"] if rca_comments else None,
        "latest_rca_comment": rca_comments[-1] if rca_comments else None,
        "recent_comments": recent_comments[-5:],
    }


def tool_jira_publish_rca(args):
    issue_key = str(args.get("issue_key", "")).strip().upper()
    rca_path = str(args.get("rca_markdown_path", "")).strip()
    rca_content = str(args.get("rca_content", "")).strip()
    mode = str(args.get("mode", "auto")).strip().lower()
    cc_users = str(args.get("cc_users", "")).strip()
    include_snippet = bool(args.get("include_code_snippet", True))

    if not issue_key:
        return {"ok": False, "error": "issue_key is required."}
    if not rca_path and not rca_content:
        return {"ok": False, "error": "Provide either rca_markdown_path or rca_content."}

    rca_pub = _load_tool_module("AY_rca_publisher", "dataflow_architect_rca_publisher.py")
    root = _find_repo_root()

    # If raw content was supplied without saving yet, also persist cleanly to the canonical RCA file
    if rca_content and not rca_path:
        out_file = root / ".gemini" / "agents" / "tools" / "review" / f"rca_{issue_key}.md"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(rca_content, encoding="utf-8")
        rca_path = str(out_file)

    return rca_pub.publish_rca(
        jira_key=issue_key,
        rca_source=rca_content if rca_content else rca_path,
        mode=mode if mode in ("auto", "update", "new") else "auto",
        cc_users=cc_users,
        include_snippet=include_snippet,
        is_raw_text=bool(rca_content),
        repo_root=root,
    )


def tool_jira_push_stories(args):
    draft_json_path = str(args.get("draft_json_path", "")).strip()
    if not draft_json_path:
        return {"ok": False, "error": "draft_json_path is required."}

    root = _find_repo_root()
    full_path = pathlib.Path(draft_json_path)
    if not full_path.is_absolute():
        full_path = root / full_path
    if not full_path.exists():
        return {"ok": False, "error": f"Draft JSON not found: {full_path}"}

    pusher = _load_tool_module("AY_ba_jira_pusher", "dataflow_architect_ba_jira_pusher.py")
    buf = io.StringIO()
    old_argv = sys.argv[:]
    old_cwd = os.getcwd()
    try:
        os.chdir(str(root))
        sys.argv = ["dataflow_architect_ba_jira_pusher.py", str(full_path)]
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            pusher.main()
        output = re.sub(r'\x1b\[[0-9;]*m', '', buf.getvalue())
        created_keys = re.findall(r'JIRA Key:\s*([A-Z0-9]+-\d+)', output)
        return {"ok": True, "created_keys": created_keys, "log": output.strip()}
    except SystemExit as se:
        output = re.sub(r'\x1b\[[0-9;]*m', '', buf.getvalue())
        return {"ok": se.code == 0, "log": output.strip()}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        sys.argv = old_argv
        os.chdir(old_cwd)


def tool_ba_export_matrix(args):
    draft_json_path = str(args.get("draft_json_path", "")).strip()
    output_csv_path = str(args.get("output_csv_path", "")).strip()
    if not draft_json_path:
        return {"ok": False, "error": "draft_json_path is required."}

    root = _find_repo_root()
    json_path = pathlib.Path(draft_json_path)
    if not json_path.is_absolute():
        json_path = root / json_path
    if not json_path.exists():
        return {"ok": False, "error": f"Draft JSON not found: {json_path}"}

    exporter = _load_tool_module("AY_ba_exporter", "dataflow_architect_ba_exporter.py")
    if output_csv_path:
        out_path = pathlib.Path(output_csv_path)
        if not out_path.is_absolute():
            out_path = root / out_path
    else:
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))
        epic_clean = str(data.get("epic_key", "epic")).replace("/", "_").replace("\\", "_")
        out_path = root / ".gemini" / "reviews" / f"{epic_clean}_requirements_matrix.csv"

    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exporter.compile_matrix_to_csv(json_path, out_path)
        return {"ok": True, "csv_path": str(out_path)}
    except SystemExit as se:
        return {"ok": se.code == 0, "csv_path": str(out_path), "log": buf.getvalue()}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def tool_ghe_get_remote_file(args):
    repo_arg = str(args.get("repo", "")).strip()
    file_path = str(args.get("file_path", "")).strip().lstrip("/")
    ref = str(args.get("ref", "")).strip()
    start_line = max(1, int(args.get("start_line", 1) or 1))
    end_line = max(start_line, int(args.get("end_line", 400) or 400))

    if not repo_arg or not file_path:
        return {"ok": False, "error": "Both 'repo' and 'file_path' are required."}

    pr_gen = _load_tool_module("AY_pr_generator", "dataflow_architect_pr_generator.py")
    root = _find_repo_root()
    creds = pr_gen.load_credentials(root)
    token = creds.get("GITHUB_TOKEN", "")
    api_url = creds.get("GITHUB_API_URL", "").rstrip("/")
    org_slug = creds.get("GITHUB_ORG_SLUG", "Abeshith")

    if not token or token == "YOUR_PERSONAL_GITHUB_TOKEN":
        return {"ok": False, "error": "GITHUB_TOKEN is missing in .credentials/export_env.local.sh"}

    repo_slug = repo_arg if "/" in repo_arg else f"{org_slug}/{repo_arg}"
    encoded_path = "/".join(urllib.parse.quote(seg) for seg in file_path.split("/"))
    url = f"{api_url}/repos/{repo_slug}/contents/{encoded_path}"
    if ref:
        url += f"?ref={urllib.parse.quote(ref)}"

    try:
        data = pr_gen.ghe_request(url, token, method="GET")
    except Exception as e:
        return {
            "ok": False,
            "error": (
                f"⚠️ GHE Fetch Failed: Unable to retrieve the actual file {repo_slug}/{file_path}. "
                f"Details: {e}"
            ),
        }

    if isinstance(data, list):
        return {
            "ok": True,
            "type": "directory",
            "repo": repo_slug,
            "path": file_path,
            "entries": [{"name": item.get("name"), "path": item.get("path"), "type": item.get("type")} for item in data],
        }

    content_b64 = data.get("content", "")
    raw_bytes = base64.b64decode(content_b64) if content_b64 else b""
    text = raw_bytes.decode("utf-8", errors="replace").replace("\r\n", "\n")
    all_lines = text.split("\n")
    sliced = all_lines[start_line - 1 : end_line]
    numbered = "\n".join(f"{idx}: {ln}" for idx, ln in enumerate(sliced, start=start_line))

    return {
        "ok": True,
        "type": "file",
        "repository": repo_slug,
        "file_path": file_path,
        "technology": _classify_single_file_tech(file_path),
        "total_lines": len(all_lines),
        "showing_lines": f"{start_line}-{min(end_line, len(all_lines))}",
        "numbered_content": numbered,
    }


def tool_ghe_find_or_upsert_pr(args):
    pr_gen = _load_tool_module("AY_pr_generator", "dataflow_architect_pr_generator.py")
    root = _find_repo_root()
    return pr_gen.upsert_pr(
        repo_root=root,
        pr_number=str(args.get("pr_number", "")).strip(),
        branch_name=str(args.get("branch", "")).strip(),
        jira_key=str(args.get("jira_key", "")).strip(),
        issue_type=str(args.get("issue_type", "")).strip(),
        summary=str(args.get("summary", "")).strip(),
        business_goal=str(args.get("business_goal", "")).strip(),
        technical_approach=str(args.get("technical_approach", "")).strip(),
        should_publish=bool(args.get("publish", True)),
        create_if_missing=bool(args.get("create_if_missing", False)),
        preserve_ai_board=bool(args.get("preserve_ai_board", True)),
    )


def tool_ghe_publish_pr_review(args):
    review_path = str(args.get("review_markdown_path") or args.get("report_path") or "").strip()
    pr_target = str(args.get("pr_target") or args.get("pr_number") or args.get("branch") or "auto").strip()
    overwrite = bool(args.get("overwrite", False))
    assign_self = bool(args.get("assign_self", False))
    reviewers_raw = str(args.get("reviewers", "")).strip()
    reviewers_list = [r.strip() for r in reviewers_raw.split(",") if r.strip()] if reviewers_raw else []

    updater = _load_tool_module("AY_pr_description_updater", "dataflow_architect_pr_description_updater.py")
    root = _find_repo_root()
    return updater.publish_review_to_pr(
        review_file_path=review_path,
        pr_target=pr_target,
        should_publish=True,
        should_overwrite=overwrite,
        should_assign_self=assign_self,
        reviewers_list=reviewers_list,
        repo_root=root,
    )


def tool_run_commit_gates(args):
    sync_pr = str(args.get("sync_pr", "")).strip() or None
    commit_gate = _load_tool_module("AY_commit_gate", "dataflow_architect_commit_gate.py")
    root = _find_repo_root()
    with contextlib.redirect_stdout(io.StringIO()):
        payload = commit_gate.run_all_gates(repo_root=root, live_pr_target=sync_pr)
    return payload


# ---------------------------------------------------------------------------
# MCP Schema Registry
# ---------------------------------------------------------------------------

MCP_TOOLS = [
    {
        "name": "AY_env_status",
        "description": (
            "Instantly checks active AY repository stack (Angular/.NET/OpenEdge ABL), "
            "active Git branch, protected-branch status, and whether JIRA_API_TOKEN and GITHUB_TOKEN "
            "are configured in .credentials/export_env.local.sh. Call this FIRST on agent startup."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "jira_get_issue",
        "description": (
            "Fetches live JIRA issue metadata (summary, description, exact issuetype, status, epic link) "
            "and checks if a prior AY RCA comment already exists on the ticket."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "issue_key": {"type": "string", "description": "JIRA key, e.g. 'SWTWIN-4621'"},
                "include_comments": {"type": "boolean", "description": "Include recent & RCA comments (default true)"},
            },
            "required": ["issue_key"],
        },
    },
    {
        "name": "jira_publish_rca",
        "description": (
            "Publishes or updates a AY Bug Root Cause Analysis (RCA) comment on JIRA immediately (<1s). "
            "Supports updating an existing RCA comment in-place (PUT) or posting a new comment (POST)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "issue_key": {"type": "string", "description": "JIRA defect key, e.g. 'SWTWIN-4621'"},
                "rca_markdown_path": {"type": "string", "description": "Path to saved RCA file, e.g. '.gemini/agents/tools/review/rca_SWTWIN-4621.md'"},
                "rca_content": {"type": "string", "description": "Optional direct RCA text (also auto-saves to rca_<KEY>.md)"},
                "mode": {"type": "string", "enum": ["auto", "update", "new"], "description": "'update' edits existing RCA comment, 'new' posts new, 'auto' updates if found"},
                "cc_users": {"type": "string", "description": "Optional comma-separated JIRA usernames to @mention"},
                "include_code_snippet": {"type": "boolean", "description": "Whether to keep the Solution Code Snippet block (default true)"},
            },
            "required": ["issue_key"],
        },
    },
    {
        "name": "jira_push_stories",
        "description": "Creates deconstructed Agile User Stories (with 4 standard Sub-tasks) or Bug/Defect tickets live on JIRA from a BA draft JSON file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_json_path": {"type": "string", "description": "Path to BA draft JSON, e.g. '.gemini/reviews/epic_SWTWIN-4200_draft.json'"},
            },
            "required": ["draft_json_path"],
        },
    },
    {
        "name": "ba_export_matrix",
        "description": "Compiles a BA requirements/defect draft JSON into an Excel-ready UTF-8-BOM CSV Requirements & UAT Test Matrix.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_json_path": {"type": "string", "description": "Path to BA draft JSON"},
                "output_csv_path": {"type": "string", "description": "Optional output CSV path"},
            },
            "required": ["draft_json_path"],
        },
    },
    {
        "name": "ghe_get_remote_file",
        "description": (
            "Fetches an exact file or directory listing from another AY repository on GitHub Enterprise "
            "with 1-based line numbers and exact single-technology classification (zero hallucination)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Repo name (e.g. 'AYBackEnd') or 'ORG/REPO'"},
                "file_path": {"type": "string", "description": "Path from repo root, e.g. 'src/Services/DealService.cs'"},
                "ref": {"type": "string", "description": "Optional branch or commit SHA"},
                "start_line": {"type": "integer", "description": "1-based start line (default 1)"},
                "end_line": {"type": "integer", "description": "1-based end line (default 400)"},
            },
            "required": ["repo", "file_path"],
        },
    },
    {
        "name": "ghe_find_or_upsert_pr",
        "description": (
            "Populates the complete .github/pull_request_template.md (Metadata, Business Goal, Technical Implementation, "
            "Impacted Files, Quality Gates) and either creates a new GHE PR or updates the open PR for the branch while preserving AI reviews."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pr_number": {"type": "string", "description": "Optional PR number (auto-detected from branch if omitted)"},
                "branch": {"type": "string", "description": "Optional branch name (defaults to active Git branch)"},
                "jira_key": {"type": "string", "description": "JIRA key, e.g. 'SWTWIN-5639'"},
                "issue_type": {"type": "string", "description": "'Defect', 'Story', 'Task', or 'Enhancement'"},
                "summary": {"type": "string", "description": "One-sentence summary of what was solved"},
                "business_goal": {"type": "string", "description": "Business necessity / symptom solved"},
                "technical_approach": {"type": "string", "description": "Short technical breakdown of changes"},
                "publish": {"type": "boolean", "description": "Publish live to GHE (default true)"},
                "create_if_missing": {"type": "boolean", "description": "Open a new PR on GHE if none exists yet (default false)"},
                "preserve_ai_board": {"type": "boolean", "description": "Preserve existing AI Review Board content on the PR (default true)"},
            },
        },
    },
    {
        "name": "ghe_publish_pr_review",
        "description": (
            "Publishes a Code Sentry or Acceptance Sentinel review report into the GHE PR's AI Verification Board "
            "(auto-initializing the PR template if missing, preserving sibling agent reviews, and optionally self-assigning & requesting reviewers)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "review_markdown_path": {"type": "string", "description": "Path to generated review markdown file"},
                "pr_number": {"type": "string", "description": "PR number or 'auto' to auto-detect from branch"},
                "branch": {"type": "string", "description": "Optional branch name when pr_number is omitted"},
                "overwrite": {"type": "boolean", "description": "Reset AI Review Board instead of merging with sibling agent reviews (default false)"},
                "assign_self": {"type": "boolean", "description": "Assign the PR to the authenticated developer (default false)"},
                "reviewers": {"type": "string", "description": "Optional comma-separated GHE usernames to request review from"},
            },
            "required": ["review_markdown_path"],
        },
    },
    {
        "name": "run_commit_gates",
        "description": (
            "Runs mandatory stack-specific Commit & PR Verification Gates (Angular: tsc, ng lint, ng test, ng build, ng build --prod; "
            ".NET: dotnet format/build/test; OpenEdge ABL: lock scan & compile; Python: py_compile/ruff/pytest), saves JSON + CI Artifact report, "
            "and optionally syncs the Robot Scanner results directly to the PR description."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "quick_mode": {"type": "boolean", "description": "Run fast commit-level targeted checks when applicable (default false = full PR gate)"},
                "sync_pr": {"type": "string", "description": "Optional 'auto' or PR number to immediately update the PR Robot Scanner board"},
            },
        },
    },
]

TOOL_HANDLERS = {
    "AY_env_status": tool_AY_env_status,
    "jira_get_issue": tool_jira_get_issue,
    "jira_publish_rca": tool_jira_publish_rca,
    "jira_push_stories": tool_jira_push_stories,
    "ba_export_matrix": tool_ba_export_matrix,
    "ghe_get_remote_file": tool_ghe_get_remote_file,
    "ghe_find_or_upsert_pr": tool_ghe_find_or_upsert_pr,
    "ghe_publish_pr_review": tool_ghe_publish_pr_review,
    "run_commit_gates": tool_run_commit_gates,
}


# ---------------------------------------------------------------------------
# Dual-Framing MCP JSON-RPC 2.0 Stdio Server Loop
# ---------------------------------------------------------------------------

def _read_message(stdin_bin):
    """Reads a JSON-RPC message supporting both newline-delimited MCP stdio and Content-Length framing."""
    while True:
        first_line = stdin_bin.readline()
        if not first_line:
            return None, None
        stripped = first_line.strip()
        if not stripped:
            continue

        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            # Consume remaining headers until empty line
            while True:
                hdr = stdin_bin.readline()
                if not hdr or hdr.strip() == b"":
                    break
            body = stdin_bin.read(length)
            return json.loads(body.decode("utf-8")), "header"
        else:
            return json.loads(stripped.decode("utf-8")), "line"


def _write_message(stdout_bin, payload, mode="line"):
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if mode == "header":
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stdout_bin.write(header + encoded)
    else:
        stdout_bin.write(encoded + b"\n")
    stdout_bin.flush()


def _handle_rpc(msg):
    method = msg.get("method", "")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    # Notifications have no 'id' — do not send a response
    if req_id is None:
        return None

    if method == "initialize":
        client_proto = params.get("protocolVersion") or "2024-11-05"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "AY", "version": "2.0.0"},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}

    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(tool_name)
        if not handler:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
            }
        try:
            result = handler(tool_args)
            is_err = not bool(result.get("ok", True))
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2, ensure_ascii=False)}],
                    "isError": is_err,
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(e)})}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio():
    stdin_bin = sys.stdin.buffer
    stdout_bin = sys.stdout.buffer
    while True:
        try:
            msg, framing = _read_message(stdin_bin)
            if msg is None:
                break
            resp = _handle_rpc(msg)
            if resp is not None:
                _write_message(stdout_bin, resp, mode=framing)
        except (KeyboardInterrupt, BrokenPipeError):
            break
        except Exception as e:
            sys.stderr.write(f"[AY-mcp] error: {e}\n")
            sys.stderr.flush()


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        print(json.dumps(tool_AY_env_status({}), indent=2, ensure_ascii=False))
    elif "--call" in sys.argv:
        idx = sys.argv.index("--call")
        if idx + 1 >= len(sys.argv):
            sys.stderr.write("Usage: python dataflow_architect_mcp_server.py --call <tool_name> ['{\"key\":\"val\"}']\n")
            sys.exit(2)
        t_name = sys.argv[idx + 1]
        raw_args = sys.argv[idx + 2] if idx + 2 < len(sys.argv) else "{}"
        fn = TOOL_HANDLERS.get(t_name)
        if not fn:
            sys.stderr.write(f"Unknown tool '{t_name}'. Available: {', '.join(TOOL_HANDLERS)}\n")
            sys.exit(2)
        parsed_args = json.loads(raw_args) if raw_args.strip() else {}
        out = fn(parsed_args)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        sys.exit(0 if out.get("ok", True) else 1)
    else:
        serve_stdio()
