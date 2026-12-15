# AY — BA Architect Output Schemas & Preview Templates

## 1. JSON Schema for `.gemini/reviews/epic_<KEY>_draft.json` (Stories)
```json
{
  "project_key": "SWTWIN",
  "epic_key": "SWTWIN-XXXX",
  "epic_summary": "<Epic Summary>",
  "stories": [
    {
      "id": "US-01",
      "title": "<Clear Story Title>",
      "issuetype": "Story",
      "priority": "High",
      "narrative": "As a <Persona>, I want to <Capability>, So that <Business Value>.",
      "acceptance_criteria": [
        "Scenario 1: <Title> — Given <Precondition>, When <Action>, Then <Expected Outcome>.",
        "Scenario 2: <Title> — Given <Precondition>, When <Action>, Then <Expected Outcome>."
      ],
      "test_cases": [
        {
          "id": "TC-01",
          "title": "<Verify ...>",
          "preconditions": "<Base state & permissions>",
          "steps": ["1. <Step 1>", "2. <Step 2>", "3. <Step 3>"],
          "test_data": "<Specific sample inputs>",
          "expected_outcome": "<Exact expected UI/API outcome>"
        }
      ]
    }
  ]
}
```

## 2. JSON Schema for `.gemini/reviews/defect_<TIMESTAMP>_draft.json` (Defects)
```json
{
  "project_key": "SWTWIN",
  "epic_key": "N/A",
  "epic_summary": "Defect Reporting",
  "stories": [
    {
      "id": "DEF-01",
      "title": "<Symptom-Focused Defect Title>",
      "issuetype": "Bug",
      "priority": "High",
      "narrative": "<Concise context: user actor, screen/module, action, and business impact>",
      "environment": "<UAT / Sprint / Dev - Browser / OS / Build>",
      "steps_to_reproduce": "1. <Step 1>\n2. <Step 2>\n3. <Step 3>",
      "expected_result": "<Expected behavior per functional spec>",
      "actual_result": "<Observed error, broken state, or crash>"
    }
  ]
}
```
