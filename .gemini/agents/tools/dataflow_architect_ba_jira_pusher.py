#!/usr/bin/env python3

# START OF AI GENERATED
# dataflow_architect_ba_jira_pusher.py
# 
# A premium, native Python tool to create deconstructed Agile User Stories,
# Defects (Bugs), and standard engineering Sub-tasks directly on your JIRA board, fully linked.
#
# Usage:
#   python dataflow_architect_ba_jira_pusher.py <DRAFT_JSON_FILE>
# END OF AI GENERATED

import os
import sys
import json
import urllib.request
import urllib.error
import pathlib

# Terminal styling colors
GREEN = '\033[0;32m'
YELLOW = '\033[1;33m'
RED = '\033[0;31m'
CYAN = '\033[0;36m'
NC = '\033[0m'

def log_info(msg): print(f"{GREEN}[INFO]{NC} {msg}")
def log_warn(msg): print(f"{YELLOW}[WARN]{NC} {msg}")
def log_error(msg): print(f"{RED}[ERROR]{NC} {msg}")

def load_credentials():
    paths = [
        pathlib.Path(".credentials/export_env.local.sh"),
        pathlib.Path("../.credentials/export_env.local.sh"),
        pathlib.Path(".gemini/agents/tools/export_env.local.sh"),
        pathlib.Path(".github/agents/tools/export_env.local.sh"),
    ]
    creds = {
        "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN", ""),
        "JIRA_BASE_URL": os.getenv("JIRA_BASE_URL", "")
    }
    for path in paths:
        if path.exists():
            for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
                line = line.strip()
                if line.startswith("export "):
                    parts = line[7:].split("=", 1)
                    if len(parts) == 2:
                        key = parts[0].strip()
                        val = parts[1].strip(' "\'')
                        if key in ["JIRA_API_TOKEN", "JIRA_BASE_URL"] and val and not creds.get(key):
                            creds[key] = val
    jira_base = creds.get("JIRA_BASE_URL", "").rstrip("/")
    if not jira_base:
        jira_base = "https://proactionca.ent.cgi.com/jira"
    elif not jira_base.endswith("/jira"):
        jira_base = f"{jira_base}/jira"
    creds["JIRA_BASE_URL"] = jira_base
    return creds

def create_jira_issue(jira_base_url, jira_token, payload):
    url = f"{jira_base_url.rstrip('/')}/rest/api/2/issue"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            "Authorization": f"Bearer {jira_token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        },
        method="POST"
    )
    with urllib.request.urlopen(req) as res:
        return json.loads(res.read().decode('utf-8'))

def format_jira_description(story, issuetype):
    narrative = story.get("narrative", "N/A")
    ac_list = story.get("acceptance_criteria", [])
    test_cases = story.get("test_cases", [])

    # Format differently if it is a Defect/Bug
    if issuetype.lower() in ["bug", "defect"]:
        steps_to_repro = story.get("steps_to_reproduce", "N/A")
        expected = story.get("expected_result", "N/A")
        actual = story.get("actual_result", "N/A")
        env = story.get("environment", "N/A")

        description = f"""h2. 📝 Defect Description & Context
{narrative}

h2. 💻 Execution Environment
* *Tested Environment:* {env}

h2. 📂 Steps to Reproduce
{steps_to_repro}

h2. ⚖️ Results Summary
* *Expected Result:* {expected}
* *Actual Result:* {actual}
"""
        return description.strip()

    # Default Story Formatting
    formatted_ac = ""
    for ac in ac_list:
        formatted_ac += f"* {ac}\n"
    if not formatted_ac:
        formatted_ac = "N/A"

    formatted_tc = ""
    for tc in test_cases:
        tc_id = tc.get("id", "TC-XX")
        tc_title = tc.get("title", "Test Case")
        tc_pre = tc.get("preconditions", "N/A")
        steps = "\n".join(tc.get("steps", []))
        data = tc.get("test_data", "N/A")
        outcome = tc.get("expected_outcome", "N/A")

        formatted_tc += f"h4. 🧪 {tc_id}: {tc_title}\n"
        formatted_tc += f"*Preconditions:* {tc_pre}\n"
        formatted_tc += f"*Steps:*\n{{code:sql}}\n{steps}\n{{code}}\n"
        formatted_tc += f"*Test Input Data:* {{{data}}}\n"
        formatted_tc += f"*Expected Outcome:* {outcome}\n\n"

    description = f"""h2. 📝 Story Narrative
{narrative}

h2. 🛡️ Acceptance Criteria (Gherkin Scenarios)
{formatted_ac}

h2. 🧪 QA/UAT Manual Test Cases
{formatted_tc if formatted_tc else 'N/A'}
"""
    return description.strip()

def create_standard_subtasks(jira_base_url, jira_token, project_key, parent_story_key, story_title):
    subtasks = [
        {"summary": "🎨 UI/Frontend Development", "desc": "Implement screens, layouts, and state controls based on user story narrative."},
        {"summary": "🔌 API/Backend Service Development", "desc": "Implement REST API endpoints, DTO contracts, and database query service logic."},
        {"summary": "🧪 Unit Testing & Spec Coverage", "desc": "Write Karma/Jasmine specs, .NET xUnit, or OpenEdge ABLUnit checks targeting code coverage index."},
        {"summary": "🛡️ Functional UAT & QA Validation", "desc": "Verify Gherkin Given-When-Then Acceptance Criteria and run manual step verification."}
    ]

    for task in subtasks:
        sub_summary = f"{task['summary']} - {story_title}"
        sub_desc = task["desc"]

        payload = {
            "fields": {
                "project": {
                    "key": project_key
                },
                "summary": sub_summary,
                "description": sub_desc,
                "issuetype": {
                    "name": "Sub-task"
                },
                "parent": {
                    "key": parent_story_key
                }
            }
        }
        try:
            res = create_jira_issue(jira_base_url, jira_token, payload)
            new_sub_key = res.get("key", "N/A")
            print(f"        └─ 🟢 Sub-task Created: {new_sub_key} ({task['summary']})")
        except Exception as e:
            log_warn(f"        └─ ⚠️ Failed to create Sub-task '{task['summary']}': {str(e)}")

def main():
    if len(sys.argv) < 2:
        log_error("Usage: python dataflow_architect_ba_jira_pusher.py <DRAFT_JSON_FILE>")
        sys.exit(1)

    json_path = pathlib.Path(sys.argv[1])
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")
    print(f"📡 {GREEN}**AY Automated JIRA Story & Defect Creator**{NC}")
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

    if not json_path.exists():
        log_error(f"Draft JSON file not found: {json_path}")
        sys.exit(1)

    # Load credentials
    creds = load_credentials()
    jira_base_url = creds.get("JIRA_BASE_URL")
    jira_token = creds.get("JIRA_API_TOKEN")

    if not jira_token:
        log_error("JIRA_API_TOKEN not found in environment or .credentials folder!")
        sys.exit(1)

    # Load metadata
    try:
        data = json.loads(json_path.read_text(encoding='utf-8-sig'))
    except Exception as e:
        log_error(f"Failed to read draft JSON: {str(e)}")
        sys.exit(1)

    epic_key = data.get("epic_key", "N/A")
    epic_summary = data.get("epic_summary", "N/A")
    stories = data.get("stories", [])

    if epic_key == "N/A":
        # Fallback if creating direct issues without Epic link
        project_key = data.get("project_key", "SWTWIN")
        epic_summary = "Ad-hoc Raised"
    else:
        project_key = epic_key.split('-')[0]

    log_info(f"Target Project: {project_key}")
    log_info(f"Parent Epic:    {epic_key} ({epic_summary})")
    log_info(f"Issues to Push: {len(stories)}")

    print(f"[ ⏳ ] Accessing JIRA API board...")
    for idx, story in enumerate(stories, 1):
        title = story.get("title", f"Deconstructed Ticket {idx}")
        issuetype = story.get("issuetype", "Story")
        if issuetype.lower() == "bug":
            issuetype = "Defect"
        
        # Suffix link to Epic summary
        if epic_key != "N/A":
            full_title = f"[{issuetype}] {title} (Link: {epic_summary})"
        else:
            full_title = f"[{issuetype}] {title}"
        
        description = format_jira_description(story, issuetype)
        priority = story.get("priority", "High")

        # Structure payload to create issue
        payload = {
            "fields": {
                "project": {
                    "key": project_key
                },
                "summary": full_title,
                "description": description,
                "issuetype": {
                    "name": issuetype
                },
                "priority": {
                    "name": priority
                }
            }
        }

        # Set assignee and reporter if specified
        if story.get("assignee"):
            payload["fields"]["assignee"] = {"name": story.get("assignee")}
        if story.get("reporter"):
            payload["fields"]["reporter"] = {"name": story.get("reporter")}

        # Add parent mapping only if parent Epic is defined and it's not a Sub-task itself
        if epic_key != "N/A" and issuetype != "Sub-task":
            payload["fields"]["parent"] = {"key": epic_key}

        print(f"[ ⏳ ] Creating {issuetype} {idx}/{len(stories)}: '{title}'...")
        try:
            res = create_jira_issue(jira_base_url, jira_token, payload)
            new_key = res.get("key", "N/A")
            print(f"[  ✔  ] **SUCCESS: {issuetype} successfully created live!**")
            print(f"        JIRA Key:  {new_key}")
            print(f"        Board Link: {jira_base_url.rstrip('/')}/browse/{new_key}")
            
            # --- AUTOMATED SUB-TASK CREATION (Only for Stories) ---
            if issuetype.lower() == "story":
                print(f"        [ ⏳ ] Autonomously generating 4 standard engineering Sub-tasks...")
                create_standard_subtasks(jira_base_url, jira_token, project_key, new_key, title)
            else:
                print(f"        [  ✔  ] Sub-tasks skipped for Bug/Defect ticket type.")
            
        except urllib.error.HTTPError as e:
            # Fallback for older JIRA Server custom field mapping if 'parent' field fails
            try:
                err_body = e.read().decode('utf-8')
                if "parent" in err_body and epic_key != "N/A":
                    log_warn("Modern Epic Parent field rejected. Attempting older JIRA Server custom field fallback...")
                    
                    payload_fallback = {
                        "fields": {
                            "project": {
                                "key": project_key
                            },
                            "summary": full_title,
                            "description": description,
                            "issuetype": {
                                "name": issuetype
                            },
                            "customfield_10008": epic_key
                        }
                    }
                    res = create_jira_issue(jira_base_url, jira_token, payload_fallback)
                    new_key = res.get("key", "N/A")
                    print(f"[  ✔  ] **SUCCESS: {issuetype} successfully created live (Fallback mapping)!**")
                    print(f"        JIRA Key:  {new_key}")
                    
                    # --- AUTOMATED SUB-TASK CREATION (Fallback context) ---
                    if issuetype.lower() == "story":
                        print(f"        [ ⏳ ] Autonomously generating 4 standard engineering Sub-tasks...")
                        create_standard_subtasks(jira_base_url, jira_token, project_key, new_key, title)
                    continue
                log_error(f"JIRA HTTP Error: {e.code}")
                print(f"Jira API Response: {err_body}")
            except Exception:
                log_error(f"Failed to create issue: HTTP {e.code}")
        except Exception as e:
            log_error(f"Failed to create issue: {str(e)}")

    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

if __name__ == "__main__":
    main()
