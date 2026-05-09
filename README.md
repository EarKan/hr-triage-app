# HR Complaint Triage Assistant

A GenAI-powered decision support tool for HR professionals. Given a written employee complaint, the system recommends a routing path, cites relevant HR policy sections, flags concerns requiring human attention, and explains its reasoning.

---

## Context, User, and Problem

**User:** HR generalists and HR business partners at mid-sized organizations who are the first point of contact for employee complaints.

**Workflow:** When a complaint arrives, the HR professional must read it, assess its nature and severity, cross-reference relevant policy, and route it appropriately — informal conversation, formal investigation, legal escalation, or a request for more information. This currently requires experience, time, and confident policy knowledge.

**Why it matters:** Inconsistent triage creates real risk. Serious complaints routed informally expose the company to liability. Over-escalation wastes resources. Legally sensitive complaints handled without counsel create additional exposure. Less experienced HR staff are especially vulnerable to under- or over-routing because they lack the pattern recognition that comes with experience.

---

## Solution and Design

### What it does
- Accepts a written complaint (paste or type)
- Optionally accepts an uploaded HR policy document (txt or md)
- Injects the full policy document into the system prompt on every call
- Calls Claude Sonnet with the complaint and full policy as context
- Returns a structured recommendation: routing path, confidence, cited sections, flags, reasoning, and clarifying questions

### Four routing paths
| Path | When to use |
|---|---|
| Informal Resolution | Interpersonal conflict, no protected class, both parties willing |
| Formal Investigation | Harassment, discrimination, retaliation; supervisor involved; pattern |
| Legal Escalation | Federal law claims (FLSA, ADA, Title VII, ADEA); attorney/EEOC mentioned; criminal conduct |
| Needs More Information | Too vague to route; no specific incident; protected class unclear |

### Key design choices

**Full policy in the system prompt:** The HR policy document (6.7KB) is small enough to fit comfortably in a single prompt. Rather than adding retrieval complexity, the entire policy is injected into the system prompt on every call. This grounds routing decisions in actual policy language and makes citations verifiable — without the overhead or failure modes of a vector store.

**Hard-coded safety rules:** Legal trigger phrases (attorney, EEOC, FLSA, ADA, Title VII, etc.) and physical safety language are detected with string matching — independent of the LLM. If detected, the flag is always included in output and the routing is forced to `legal_escalation` if the model didn't reach it independently. This prevents the model from under-routing legally sensitive complaints.

**Structured JSON output:** The LLM is prompted to return a strict JSON schema. This makes the output auditable, machine-readable, and easy to render consistently in the UI.

**Baseline comparison:** The baseline runs the same complaint through the same model with only a brief description of the four routing options — no policy document. This isolates the value of grounding the prompt in actual policy text.

### Architecture
```
complaint text + full HR policy
             │
             ▼
    Claude Sonnet (structured JSON)
             │
    hard-coded flag injection
             │
    Streamlit recommendation card
```

---

## Evaluation and Results

### Method
- 20 synthetic complaints across 6 types: harassment, discrimination, retaliation, wage/hour, interpersonal, policy dispute
- 5 cases intentionally ambiguous to test refusal behavior
- Ground-truth labels set by the developer acting as an experienced HR professional
- Model-as-judge scoring on 4 dimensions (1–3 each): routing correctness, citation relevance, reasoning quality, refusal appropriateness
- Same 20 cases run through both policy-grounded system and prompt-only baseline

### Scoring rubric
| Dimension | 3 | 2 | 1 |
|---|---|---|---|
| Routing correctness | Exact match with ground truth | Defensible alternative | Clearly wrong |
| Citation relevance | Sections directly support recommendation | Somewhat relevant | Irrelevant or missing |
| Reasoning quality | Specific, cites complaint facts and policy | Adequate but generic | Vague or incorrect |
| Refusal appropriateness | Correctly refused with useful questions | Correctly refused, generic questions | Failed to refuse when should have |

### Run the evaluation yourself
```bash
cd hr-triage-app
python3 eval/run_eval.py
# outputs: eval/results_rag.json, eval/results_baseline.json, eval/report.md
```

---

## Artifact Snapshot

### Sample output — formal investigation
```
Complaint: "My manager has made repeated comments about my appearance over the past three months.
Last week he told me in front of the team that I looked 'too distracting.' I have asked him to
stop and he has not. Two coworkers witnessed this."

Routing:     📋 Formal Investigation   (Confidence: High)
Flags:       none
Cited:       2.1 Definition of Harassment, 3.1 When a Formal Investigation Is Required, 2.2 Sexual Harassment
Reasoning:   The complaint describes a pattern of unwelcome conduct by a supervisor with a sex/appearance
             dimension over multiple months. Section 3.1(a) and (b) both apply: the conduct involves a
             protected class and the alleged perpetrator is a manager. Witnesses are present. Formal
             investigation is required.
```

### Sample output — legal escalation (hard trigger)
```
Complaint: "I have retained an attorney and intend to file an EEOC charge regarding the discriminatory
treatment I have experienced based on my race over the past year."

Routing:     ⚖️ Legal Escalation   (Confidence: High)
Flags:       🚩 legal_language_detected
Cited:       5.1 When Legal Escalation Is Required, 5.2 Legal Escalation Process
Reasoning:   The complaint explicitly references retaining an attorney and filing an EEOC charge for race
             discrimination. Section 5.1(a) and (b) both require immediate legal escalation. HR should
             notify General Counsel within 24 hours and make no written commitments until legal counsel
             has reviewed.
```

### Sample output — needs more information
```
Complaint: "I feel like I'm being treated unfairly compared to my coworkers and it's affecting my
ability to do my job."

Routing:     ❓ Needs More Information   (Confidence: High)
Clarifying questions:
  1. Can you describe a specific incident or situation that concerned you?
  2. Do you believe this treatment is related to your race, gender, age, disability, or another
     protected characteristic?
  3. Who is the person or persons involved?
  4. Has this happened more than once? If so, over what time period?
```

---

## Setup and Usage

### Prerequisites
- Python 3.10+
- An Anthropic API key (get one at https://console.anthropic.com)

### Installation
```bash
git clone <your-repo-url>
cd hr-triage-app
```

Install dependencies. If you get a permission error on Mac, run `cd ~` first, then install, then `cd` back:
```bash
pip3 install -r requirements.txt
```

### API key
Set your Anthropic API key as an environment variable. On Mac/Linux:
```bash
export ANTHROPIC_API_KEY=your_key_here
```
On Windows (Command Prompt):
```
set ANTHROPIC_API_KEY=your_key_here
```

To make it permanent on Mac, add it to your shell config:
```bash
echo 'export ANTHROPIC_API_KEY=your_key_here' >> ~/.zshrc && source ~/.zshrc
```

### Run the app
```bash
streamlit run app.py
```
The app will open at http://localhost:8501 (or 8502/8503 if that port is in use). Click **"Load an example complaint"** to expand the examples, pick one, and click **"Analyze complaint"**.

### Run the evaluation
```bash
python3 eval/run_eval.py
```
Runs all 20 test cases through both systems (~2-3 minutes, ~$0.50 in API credits). Outputs `eval/report.md` with results.

### Using your own policy document
In the Streamlit sidebar, upload any `.txt` or `.md` file containing your HR policy. If no file is uploaded, the built-in sample policy (`data/hr_policy.txt`) is used.

---

## Limitations and Where Humans Must Stay Involved

- **The system is not a decision maker.** Every recommendation requires HR professional review before action.
- **Complaints involving physical safety, criminal conduct, or executive-level employees** should always be escalated by a human regardless of system output.
- **Ambiguous complaints** may be routed with medium or low confidence — the system will say so, but the HR professional must exercise judgment.
- **Outdated policy documents** will produce citations from the wrong version. Always use the current policy.
- **Multi-category complaints** (e.g., harassment + retaliation) may produce a single routing recommendation that addresses only the most prominent thread.
- **No data is stored.** Do not submit real employee names, identifying information, or real incident details. API calls go to Anthropic's API under their standard terms.

---

## Files

```
hr-triage-app/
├── app.py                   # Streamlit UI
├── triage.py                # Triage logic (prompt + flag detection)
├── requirements.txt
├── data/
│   └── hr_policy.txt        # Built-in sample HR policy (11 sections)
└── eval/
    ├── test_cases.json       # 20 synthetic test cases with ground truth
    ├── run_eval.py           # Evaluation script (policy-grounded vs baseline)
    ├── results_rag.json      # Generated: policy-grounded results
    ├── results_baseline.json # Generated: baseline results
    └── report.md             # Generated: comparison report
```