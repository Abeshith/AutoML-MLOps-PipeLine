#!/usr/bin/env python3
"""
AY — Universal DevOps Assistant Launcher
Supports both Antigravity CLI (`agy`) and Gemini CLI (`gemini`) across Windows, macOS, and Linux.
"""

import re
import shutil
import subprocess
import sys
import os

# Fix encoding for Windows console
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

GREEN = '\033[0;32m'
CYAN = '\033[0;36m'
RED = '\033[0;31m'
NC = '\033[0m'

AGENTS = {
    '1': ("ay-delivery-manager", "JIRA Key or Ticket ID"),
    '2': ("ay-ba-architect", "JIRA Epic Key or Feature scope"),
    '3': ("ay-rca-oracle", "JIRA Defect/Bug Key"),
    '4': ("ay-acceptance-sentinel", "PR Number or JIRA Key"),
    '5': ("ay-code-sentry", "PR Number or target branch"),
}


def print_welcome(cli_name):
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")
    print(f"👋 {GREEN}**Welcome to CGI AY DevOps Engineering Assistant!**{NC} (CLI: `{cli_name}`)")
    print("Which specialist workflow would you like to run today?\n")
    print(f"  [{GREEN}1{NC}] **AY-delivery-manager**    - Master DevOps Delivery Pipeline Orchestrator")
    print(f"  [{GREEN}2{NC}] **AY-ba-architect**       - Agile Product Engineering & Epic Deconstruction")
    print(f"  [{GREEN}3{NC}] **AY-rca-oracle**          - JIRA Defect Root Cause Analysis")
    print(f"  [{GREEN}4{NC}] **AY-acceptance-sentinel** - Autonomous Feature Developer & Fixer")
    print(f"  [{GREEN}5{NC}] **AY-code-sentry**         - Multi-Stack PR Code Quality & WCAG Reviewer\n")
    print(f"Type 1-5, or tag directly (e.g., {CYAN}@AY-rca-oracle SWTWIN-4940{NC}):")
    print(f"{CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{NC}")


def resolve_cli(preferred=None):
    if preferred in ("agy", "gemini"):
        return preferred
    if shutil.which("agy"):
        return "agy"
    return "gemini"


def main():
    preferred_cli = None
    if "--cli" in sys.argv:
        idx = sys.argv.index("--cli")
        if idx + 1 < len(sys.argv):
            preferred_cli = sys.argv[idx + 1].strip().lower()

    cli_name = resolve_cli(preferred_cli)
    print_welcome(cli_name)

    try:
        user_input = input("Enter option (1-5) or direct command: ").strip()
    except (KeyboardInterrupt, EOFError):
        print("\nOperation cancelled.")
        sys.exit(0)

    if not user_input:
        print(f"{RED}Input cannot be empty. Exiting.{NC}")
        sys.exit(1)

    direct_match = re.match(
        r'^@?(ay-delivery-manager|ay-ba-architect|ay-rca-oracle|ay-code-sentry|ay-acceptance-sentinel)\s+(.*)',
        user_input,
        re.IGNORECASE,
    )

    if direct_match:
        agent = direct_match.group(1).lower()
        prompt_text = direct_match.group(2).strip()
    elif user_input in AGENTS:
        agent, prompt_header = AGENTS[user_input]
        try:
            prompt_text = input(f"Enter your {GREEN}{prompt_header}{NC} for {GREEN}{agent}{NC}: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled.")
            sys.exit(0)
        if not prompt_text:
            print(f"{RED}Input cannot be empty.{NC}")
            sys.exit(1)
    else:
        print(f"{RED}Invalid option selected. Please select 1, 2, 3, 4, or 5.{NC}")
        sys.exit(1)

    if cli_name == "agy":
        cmd = ["agy", "--agent", agent, "-i", prompt_text]
    else:
        cmd = ["gemini", f"@{agent} {prompt_text}"]

    print(f"\n🔄 [ ⏳ ] Launching {cli_name}: {CYAN}{' '.join(cmd)}{NC}...")
    try:
        import os
        env = os.environ.copy()
        subprocess.run(cmd, check=True, env=env, shell=True)
    except FileNotFoundError:
        print(f"{RED}Error: '{cli_name}' CLI is not found in your system PATH.{NC}")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"{RED}Session exited with code {e.returncode}{NC}")
        sys.exit(e.returncode)


if __name__ == "__main__":
    main()
