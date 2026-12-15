#!/usr/bin/env python3
"""
AY — High-Speed JIRA RCA Publisher & Comment Updater
Supports both CLI execution and direct in-memory import by dataflow_architect_mcp_server.py.
"""

import base64
import json
import os
import pathlib
import re
import ssl
import sys
import urllib.error
import urllib.request

GREEN = '\033[0;32m'
YELLOW = '\033[1;33m'
RED = '\033[0;31m'
BLUE = '\033[0;34m'
NC = '\033[0m'


def log_info(msg):
    print(f"{GREEN}[INFO]{NC} {msg}")


def log_warn(msg):
    print(f"{YELLOW}[WARN]{NC} {msg}")


def log_error(msg):
    print(f"{RED}[ERROR]{NC} {msg}", file=sys.stderr)


LANG_MAP = {
    'typescript': 'javascript',
    'ts': 'javascript',
    'javascript': 'javascript',
    'js': 'javascript',
    'csharp': 'csharp',
    'cs': 'csharp',
    'html': 'html',
    'scss': 'css',
    'css': 'css',
    'json': 'json',
    'abl': 'sql',
    'progress': 'sql',
    'sql': 'sql',
    'py': 'python',
    'python': 'python',
    'yml': 'yaml',
    'yaml': 'yaml',
    '': 'none',
}

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fast_urlopen(req, timeout=15):
    """Executes HTTP requests with fast timeout and corporate WPAD proxy fallback."""
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except Exception:
        return _DIRECT_OPENER.open(req, timeout=timeout)


def find_repo_root():
    cwd = pathlib.Path.cwd().resolve()
    for candidate in [cwd, *cwd.parents]:
        if (candidate / ".git").exists() or (candidate / ".gemini").exists():
            return candidate
    return cwd


def load_credentials(repo_root=None):
    root = pathlib.Path(repo_root) if repo_root else find_repo_root()
    paths = [
        root / ".credentials" / "export_env.local.sh",
        root.parent / ".credentials" / "export_env.local.sh",
        root / ".github" / "github-copilot" / "tools" / "export_env.local.sh",
        root / ".gemini" / "agents" / "tools" / "export_env.local.sh",
    ]
    file_creds = {}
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
                        if key and val and key not in file_creds:
                            file_creds[key] = val
                        elif key in ("JIRA_EMAIL", "JIRA_USERNAME") and val and "JIRA_USER" not in file_creds:
                            file_creds["JIRA_USER"] = val
            except Exception:
                pass

    creds = {
        "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN") or file_creds.get("JIRA_API_TOKEN", ""),
        "JIRA_BASE_URL": os.getenv("JIRA_BASE_URL") or file_creds.get("JIRA_BASE_URL", "https://proactionca.ent.cgi.com/jira"),
        "JIRA_USER": os.getenv("JIRA_USER") or os.getenv("JIRA_EMAIL") or file_creds.get("JIRA_USER", ""),
        "GITHUB_TOKEN": os.getenv("GITHUB_TOKEN") or file_creds.get("GITHUB_TOKEN", ""),
        "GITHUB_API_URL": os.getenv("GITHUB_API_URL") or file_creds.get("GITHUB_API_URL", "https://github.pascsource.ent.cgi.com/api/v3"),
        "GITHUB_ORG_SLUG": os.getenv("GITHUB_ORG_SLUG") or file_creds.get("GITHUB_ORG_SLUG", "TWIN-SNCE-SEWS"),
    }
    jira_base = creds.get("JIRA_BASE_URL", "").rstrip("/")
    if not jira_base:
        jira_base = "https://proactionca.ent.cgi.com/jira"
    elif not jira_base.endswith("/jira"):
        jira_base = f"{jira_base}/jira"
    creds["JIRA_BASE_URL"] = jira_base
    return creds


def build_jira_headers(creds):
    token = creds.get("JIRA_API_TOKEN", "").strip()
    if token.startswith("Bearer "):
        auth = token
    elif token.startswith("Basic "):
        auth = token
    elif ":" in token:
        b64 = base64.b64encode(token.encode("utf-8")).decode("ascii")
        auth = f"Basic {b64}"
    else:
        auth = f"Bearer {token}"
    return {
        "Authorization": auth,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def is_already_jira_wiki(text):
    """Detects whether the report is already written in JIRA-Wiki notation."""
    has_wiki_heading = bool(re.search(r'(?m)^h[1-6]\.\s+', text))
    has_wiki_code = '{code' in text
    has_md_fence = '```' in text
    return (has_wiki_heading or has_wiki_code) and not has_md_fence


def md_to_jira_wiki(text):
    """Converts Markdown to JIRA-Wiki safely, skipping conversion if already JIRA-Wiki."""
    text = text.replace("\r\n", "\n")
    if is_already_jira_wiki(text):
        return re.sub(r'SmartJiraRCAAgent', 'AY — RCA Oracle', text)

    lines = text.split('\n')
    out = []
    in_code = False
    in_wiki_code = False
    code_indent = ''

    for line in lines:
        if '{code' in line and not in_code:
            if not in_wiki_code:
                in_wiki_code = True
            elif line.strip() == '{code}':
                in_wiki_code = False
            out.append(line)
            continue
        if in_wiki_code:
            out.append(line)
            continue

        code_fence = re.match(r'^(\s*)```(\w*)', line)
        if code_fence and not in_code:
            in_code = True
            code_indent = code_fence.group(1)
            raw_lang = code_fence.group(2).lower()
            code_lang = LANG_MAP.get(raw_lang, raw_lang or 'none')
            out.append('{code:' + code_lang + '}')
            continue

        if re.match(r'^\s*```\s*$', line) and in_code:
            in_code = False
            out.append('{code}')
            continue

        if in_code:
            if code_indent and line.startswith(code_indent):
                out.append(line[len(code_indent):])
            else:
                out.append(line)
            continue

        if re.match(r'^#{6} ', line):
            line = 'h6. ' + line[7:]
        elif re.match(r'^#{5} ', line):
            line = 'h5. ' + line[6:]
        elif re.match(r'^#{4} ', line):
            line = 'h4. ' + line[5:]
        elif re.match(r'^#{3} ', line):
            line = 'h3. ' + line[4:]
        elif re.match(r'^#{2} ', line):
            line = 'h2. ' + line[3:]
        elif re.match(r'^# ', line):
            line = 'h1. ' + line[2:]

        list_match = re.match(r'^(\s*)([-*])\s+(.*)', line)
        if list_match and not line.lstrip().startswith('* *'):
            indent = list_match.group(1)
            content = list_match.group(3)
            line = ('** ' if len(indent) >= 2 else '* ') + content

        line = re.sub(r'^---+$', '----', line)
        line = re.sub(r'\*\*(.+?)\*\*', r'*\1*', line)
        line = re.sub(r'`([^`]+)`', r'{{\1}}', line)
        line = re.sub(r'SmartJiraRCAAgent', 'AY — RCA Oracle', line)
        out.append(line)

    return '\n'.join(out)


def strip_solution_snippets(wiki_text):
    """Optionally omits raw solution code snippets when developer selects NO."""
    cleaned = re.sub(
        r'\*\s*\*🟢 This is the Solution Code Snippet.*?(?:\{code\}|\Z)',
        '* *🟢 Solution Code Snippet:* _Omitted from JIRA comment per developer preference._',
        wiki_text,
        flags=re.DOTALL,
    )
    return cleaned


def apply_cc_footer(wiki_text, cc_users):
    """Removes template placeholder CC lines and appends clean dynamic CC mentions."""
    # Remove any static template CC line if present
    wiki_text = re.sub(r'(?m)^----\n\*CC:\*\s*\[~dipty\.payal\]\s*\[~suresh\.kurapati\]\s*\n?', '', wiki_text)
    if not cc_users:
        return wiki_text.strip()

    usernames = [u.strip().lstrip('@~[]') for u in cc_users.split(',') if u.strip()]
    if not usernames:
        return wiki_text.strip()

    mentions = ' '.join(f'[~{u}]' for u in usernames)
    if re.search(r'(?m)^\*CC:\*', wiki_text):
        wiki_text = re.sub(r'(?m)^\*CC:\*.*$', f'*CC:* {mentions}', wiki_text)
        return wiki_text.strip()

    return f"{wiki_text.strip()}\n\n----\n*CC:* {mentions}\n"


def find_existing_rca_comment(jira_base_url, headers, jira_key):
    """Checks if a prior AY RCA comment exists on the JIRA ticket and returns its comment ID."""
    url = f"{jira_base_url.rstrip('/')}/rest/api/2/issue/{jira_key}/comment"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with fast_urlopen(req, timeout=12) as res:
            data = json.loads(res.read().decode("utf-8"))
            comments = data.get("comments", [])
            for comment in reversed(comments):
                body = comment.get("body", "") or ""
                if (
                    "Technical Bug Root Cause Analysis" in body
                    or "AY — RCA Oracle" in body
                    or "AY RCA Oracle" in body
                ):
                    return comment.get("id")
    except Exception:
        pass
    return None


def publish_rca(
    jira_key,
    rca_source,
    mode="auto",
    cc_users="",
    include_snippet=True,
    is_raw_text=False,
    repo_root=None,
):
    """
    Publishes or updates an RCA comment on JIRA in sub-second time.
    mode: 'auto' (update existing if found, else post new), 'update', or 'new'
    """
    creds = load_credentials(repo_root)
    jira_token = creds.get("JIRA_API_TOKEN", "")
    jira_base_url = creds.get("JIRA_BASE_URL", "https://proactionsc.ent.cgi.com/jira")

    if not jira_token or jira_token == "YOUR_PERSONAL_JIRA_TOKEN":
        return {
            "ok": False,
            "error": "JIRA_API_TOKEN is not configured in .credentials/export_env.local.sh",
        }

    if is_raw_text:
        raw_content = rca_source
    else:
        rca_path = pathlib.Path(rca_source)
        if not rca_path.is_absolute() and repo_root:
            rca_path = pathlib.Path(repo_root) / rca_path
        if not rca_path.exists():
            return {"ok": False, "error": f"RCA file not found: {rca_path}"}
        raw_content = rca_path.read_text(encoding="utf-8")

    wiki_text = md_to_jira_wiki(raw_content)
    if not include_snippet:
        wiki_text = strip_solution_snippets(wiki_text)
    wiki_text = apply_cc_footer(wiki_text, cc_users)

    headers = build_jira_headers(creds)
    existing_comment_id = None
    if mode in ("auto", "update"):
        existing_comment_id = find_existing_rca_comment(jira_base_url, headers, jira_key)

    if existing_comment_id and mode in ("auto", "update"):
        url = f"{jira_base_url.rstrip('/')}/rest/api/2/issue/{jira_key}/comment/{existing_comment_id}"
        http_method = "PUT"
        action_taken = "updated"
    else:
        url = f"{jira_base_url.rstrip('/')}/rest/api/2/issue/{jira_key}/comment"
        http_method = "POST"
        action_taken = "created"

    payload = json.dumps({"body": wiki_text}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method=http_method)

    try:
        with fast_urlopen(req, timeout=15) as res:
            response_data = json.loads(res.read().decode("utf-8"))
            comment_id = response_data.get("id", existing_comment_id)
            issue_url = f"{jira_base_url.rstrip('/')}/browse/{jira_key}"
            return {
                "ok": True,
                "action": action_taken,
                "comment_id": str(comment_id),
                "issue_key": jira_key,
                "issue_url": issue_url,
                "comment_url": f"{issue_url}?focusedCommentId={comment_id}#comment-{comment_id}",
            }
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        return {
            "ok": False,
            "error": f"JIRA HTTP {e.code}: {err_body[:500]}",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def main():
    if len(sys.argv) < 3:
        log_error(
            "Usage: python dataflow_architect_rca_publisher.py <JIRA_KEY> <RCA_MARKDOWN_FILE> "
            "[--cc <usernames>] [--update|--new] [--no-snippet]"
        )
        sys.exit(1)

    jira_key = sys.argv[1].strip()
    rca_file_path = sys.argv[2].strip()
    cc_users = ""
    mode = "auto"
    include_snippet = True

    args = sys.argv[3:]
    i = 0
    while i < len(args):
        if args[i] == "--cc" and i + 1 < len(args):
            cc_users = args[i + 1]
            i += 2
        elif args[i] == "--update":
            mode = "update"
            i += 1
        elif args[i] == "--new":
            mode = "new"
            i += 1
        elif args[i] == "--no-snippet":
            include_snippet = False
            i += 1
        else:
            i += 1

    log_info(f"[ ⏳ ] Publishing RCA for {jira_key} (mode={mode})...")
    result = publish_rca(
        jira_key=jira_key,
        rca_source=rca_file_path,
        mode=mode,
        cc_users=cc_users,
        include_snippet=include_snippet,
    )

    if not result.get("ok"):
        log_error(result.get("error", "Unknown error"))
        sys.exit(1)

    log_info(f"🎉 [  ✔  ] RCA comment {result['action']} on JIRA!")
    print(f"[  ✔  ] Comment ID: {result['comment_id']}")
    print(f"[  ✔  ] Direct Link: {result['comment_url']}")


if __name__ == "__main__":
    main()
