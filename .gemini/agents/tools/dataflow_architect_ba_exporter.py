#!/usr/bin/env python3

# START OF AI GENERATED
# dataflow_architect_ba_exporter.py
# 
# A premium, native Python tool for Business Analysts and Consultants.
# Parses structured requirements JSON and exports an Excel-compatible CSV Requirements & Test Matrix.
# Utilizes UTF-8 with BOM (utf-8-sig) to ensure Microsoft Excel launches the file with correct formatting.
#
# Usage:
#   python dataflow_architect_ba_exporter.py <DRAFT_JSON_FILE> [--output <dest_path>]
# END OF AI GENERATED

import os
import sys
import json
import csv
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

def compile_matrix_to_csv(json_path, output_path):
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")
    print(f"📊 {GREEN}**AY BA Requirements-to-Test Matrix Compiler**{NC}")
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

    if not json_path.exists():
        log_error(f"Structured requirements JSON file not found: {json_path}")
        sys.exit(1)

    # 1. Parse JSON Payload
    log_info(f"Loading requirement metadata from: {json_path.name}")
    try:
        data = json.loads(json_path.read_text(encoding='utf-8-sig'))
    except Exception as e:
        log_error(f"Failed to parse requirements JSON structure: {str(e)}")
        sys.exit(1)

    epic_key = data.get("epic_key", "N/A")
    epic_summary = data.get("epic_summary", "N/A")
    stories = data.get("stories", [])

    log_info(f"Epic Key:      {epic_key}")
    log_info(f"Epic Summary:  {epic_summary}")
    log_info(f"User Stories:  {len(stories)} parsed")

    # Ensure output parent directories exist
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 2. Write CSV Matrix
    log_info(f"Compiling tabular matrix to: {output_path.name}")
    
    # Headers for Excel Requirements & UAT Matrix
    headers = [
        "Epic Key", 
        "Epic Summary", 
        "Story ID", 
        "Story Title", 
        "Story Narrative", 
        "Acceptance Criteria (AC)", 
        "Test Case ID", 
        "Test Case Title", 
        "Preconditions", 
        "Test Action Steps", 
        "Test Input Data", 
        "Expected Outcome"
    ]

    try:
        # Use utf-8-sig to write UTF-8 with BOM (essential for Excel auto-parsing)
        with open(output_path, mode='w', newline='', encoding='utf-8-sig') as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(headers)

            for story in stories:
                story_id = story.get("id", "N/A")
                story_title = story.get("title", "N/A")
                story_narrative = story.get("narrative", "N/A")
                
                # Format Acceptance Criteria list into a clean new-line block
                ac_list = story.get("acceptance_criteria", [])
                formatted_ac = "\n\n".join(ac_list) if isinstance(ac_list, list) else str(ac_list)

                test_cases = story.get("test_cases", [])
                
                # If no test cases are drafted, write a row with story/defect requirements
                if not test_cases:
                    issuetype = story.get("issuetype", "Story").lower()
                    if issuetype in ["bug", "defect"]:
                        env = story.get("environment", "N/A")
                        steps_repro = story.get("steps_to_reproduce", "N/A")
                        expected = story.get("expected_result", "N/A")
                        actual = story.get("actual_result", "N/A")
                        writer.writerow([
                            epic_key, epic_summary, story_id, f"[Defect] {story_title}", story_narrative,
                            "N/A", "DEF-REPRO", "Reproduction Verification", env, steps_repro, f"Actual Result: {actual}", expected
                        ])
                    else:
                        writer.writerow([
                            epic_key, epic_summary, story_id, story_title, story_narrative,
                            formatted_ac, "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"
                        ])
                    continue

                for tc in test_cases:
                    tc_id = tc.get("id", "N/A")
                    tc_title = tc.get("title", "N/A")
                    tc_pre = tc.get("preconditions", "N/A")
                    
                    # Format steps list
                    steps_list = tc.get("steps", [])
                    formatted_steps = "\n".join(steps_list) if isinstance(steps_list, list) else str(steps_list)
                    
                    tc_data = tc.get("test_data", "N/A")
                    tc_outcome = tc.get("expected_outcome", "N/A")

                    writer.writerow([
                        epic_key, epic_summary, story_id, story_title, story_narrative,
                        formatted_ac, tc_id, tc_title, tc_pre, formatted_steps, tc_data, tc_outcome
                    ])

        print(f"[  ✔  ] **SUCCESS: Matrix successfully generated!**")
        print(f"📍 Excel Download Link: {output_path.absolute()}")
        print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")

    except Exception as e:
        log_error(f"Error compiling requirements matrix: {str(e)}")
        sys.exit(1)

def main():
    if len(sys.argv) < 2:
        log_error("Usage: python dataflow_architect_ba_exporter.py <DRAFT_JSON_FILE> [--output <dest_path>]")
        sys.exit(1)

    json_path = pathlib.Path(sys.argv[1])
    
    # Setup default output path
    epic_name_clean = "epic"
    try:
        data = json.loads(json_path.read_text(encoding='utf-8-sig'))
        epic_name_clean = data.get("epic_key", "epic").replace("/", "_").replace("\\", "_")
    except Exception:
        pass
        
    output_path = pathlib.Path(f".gemini/reviews/{epic_name_clean}_requirements_matrix.csv")

    args = sys.argv[2:]
    if "--output" in args:
        try:
            idx = args.index("--output")
            output_path = pathlib.Path(args[idx + 1])
        except (ValueError, IndexError):
            log_error("Invalid --output path specified.")
            sys.exit(1)

    compile_matrix_to_csv(json_path, output_path)

if __name__ == "__main__":
    main()
