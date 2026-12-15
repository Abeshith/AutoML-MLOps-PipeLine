# AY Project Guidelines

## AI Agent Operational Integrity: Clean Sandbox Pattern

To maintain a clean developer environment, prevent triggering local file-watchers (e.g., Angular Dev Server hot-reloading), and avoid cluttering the Source Control tree, all AY AI agents MUST adhere to the following rules:

### 1. In-Memory Reasoning & Drafting
* **In-Memory First**: All file diffs, code analysis, intermediate drafts, and diagnostic iterations MUST be performed entirely in-memory within the agent's LLM context window.
* **No Unnecessary Local Files**: Never write draft files, intermediate files, or temporary diagnostic markdown files directly inside the workspace folders.

### 2. Output and Persistence Isolation
* **Single-Write Transactions**: Agents must only write files once—specifically for the final, completed output artifact (e.g., final `.md` reviews or RCA reports).
* **System Temp Redirection**: For heavy processing or script logs where temporary files are technically unavoidable, write them strictly to the system's OS-level temp directory (e.g., `%TEMP%` or `C:\Users\...\.gemini\tmp\`) which is completely outside the git-tracked workspace.

### 3. File Visibility and Exclusions
* Keep all automation-related and output directories (like `.gemini/reviews/` or `.gemini/agents/tools/review/`) hidden from the VS Code explorer by configuring exclusions in `.vscode/settings.json`.

---

## Git Branch Safeguards & Protection (Generic Repository Guard)

To enforce professional software engineering standards, avoid accidental direct commits to production branches, and align with CGI AY branching policies, all agents MUST enforce the following safeguards:

### 1. Mandatory Branch Verification
* **Pre-Commit Check**: Before staging, committing, or pushing any code modifications, the agent MUST run `git status` or a branch check to identify the currently active local branch.
* **Protected Branches**: `master`, `main`, and `develop` are classified as **strictly protected branches**.

### 2. Prohibited Direct Commits
* **Direct Commits Blocked**: Agents are **strictly forbidden** from staging, committing, or pushing code modifications directly to a protected branch unless an explicit user override is provided with a valid reason.
* **Proactive Branch Warning**: If the local workspace is currently on a protected branch, the agent must immediately stop and present a warning suggestion:
  * 💬 *"Warning: You are currently on the protected '<BRANCH_NAME>' branch. Committing directly to this branch violates CGI AY standards. Shall I create a new feature branch for you first (e.g., `feature/SWTWIN-XXXX-description`)? [YES (Default) / NO]"*

### 3. Automatic Feature Branch Creation
* If the user selects **YES** (or hits Enter), the agent must:
  1. Prompt for or auto-generate a valid branch name based on the current JIRA Key or task description.
  2. Execute the branch creation commands:
     ```bash
     git checkout -b feature/SWTWIN-XXXX-description
     ```
  3. Perform the commit and push on the newly created feature branch, keeping the protected branches perfectly safe.

### 4. Cross-Technology & Team Portability
* This rule is fully generic and **must be respected across all technologies** (Angular/TS, .NET/C#, Progress OpenEdge ABL, Python, SQL) and all engineering repositories/teams within the AY ecosystem.

### 5. Strict Pull Request Merging (GHE PR-Only)
* **Local Merges Prohibited**: Agents are **strictly forbidden** from merging feature branches into protected branches (`master`, `main`, `develop`) locally.
* **PR-Only Policy**: All merges to protected branches must occur exclusively on GitHub/GHE via a **Pull Request**. The agent must only push the feature branch and direct the developer to open and merge the PR through the web UI. This ensures branch protection policies (reviews, status checks) are properly enforced.

---

## ContexLynx Lite (`cgc-lite`) Offline Code Graph Integration

`AYFrontEnd` is indexed in the local **ContexLynx Lite (`cgc-lite`)** code graph and mounted via MCP (`cgc-lite` in `.gemini/settings.json` and `.agents/plugins/AY/mcp_config.json` through `.gemini/agents/tools/cgc_lite_mcp_launcher.py`).

1. **Graph-First Code Exploration**: Prefer `cgc-lite` MCP tools (`search_graph`, `get_code`, `callers`, `impact_of_change`, `shortest_path`, `change_safety`, `discover_execution_flows`, `graph_health_receipt`) with `project: "AYFrontEnd"` before broad repository-wide grep/file scans.
2. **CLI Fallback**: If MCP tools are not yet reloaded in an active CLI session, invoke `python .gemini/agents/tools/cgc_lite_mcp_launcher.py --call <tool_name> '{"project":"AYFrontEnd", ...}'` or `--ensure-indexed`.
3. **Clean Sandbox Compliance**: Keep the SQLite code graph strictly in `%LOCALAPPDATA%\ContexLynxLite\data\graph.db` (outside the git-tracked workspace).
