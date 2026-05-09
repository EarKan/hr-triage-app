"""
triage.py — Core logic for the HR Complaint Triage Assistant.

Loads the full HR policy into the system prompt and calls Claude to produce
a structured triage recommendation. No retrieval, no vector store.
"""

import re
import json
import os
from anthropic import Anthropic

client = Anthropic()

LEGAL_TRIGGER_PHRASES = [
    "attorney", "lawyer", "lawsuit", "litigation", "eeoc", "nlrb", "dol",
    "flsa", "ada", "title vii", "adea", "fmla", "osha", "hostile work environment",
    "discrimination charge", "file a charge", "legal action", "civil rights",
    "whistleblower", "retaliation claim",
]

SAFETY_TRIGGER_PHRASES = [
    "assault", "attacked", "hit me", "threatened to hurt", "weapon", "gun",
    "knife", "physical violence", "afraid for my safety", "called the police",
]


# ── Flag detection ─────────────────────────────────────────────────────────────

def detect_flags(complaint: str) -> list[str]:
    flags = []
    lower = complaint.lower()
    if any(phrase in lower for phrase in LEGAL_TRIGGER_PHRASES):
        flags.append("legal_language_detected")
    if any(phrase in lower for phrase in SAFETY_TRIGGER_PHRASES):
        flags.append("physical_safety_concern")
    names = re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", complaint)
    if names:
        flags.append(f"named_parties: {', '.join(set(names[:3]))}")
    return flags


# ── Prompts ───────────────────────────────────────────────────────────────────

def build_system_prompt(policy_text: str) -> str:
    return f"""You are an expert HR policy analyst assistant helping HR professionals triage employee complaints.

Below is the company's full HR policy handbook. Use it to ground your recommendation.

=== HR POLICY HANDBOOK ===
{policy_text}
=== END POLICY ===

You must respond with a JSON object only — no preamble, no markdown fences, no explanation outside the JSON.

The JSON must have exactly these fields:
{{
  "routing": one of ["informal_resolution", "formal_investigation", "legal_escalation", "needs_more_information"],
  "confidence": one of ["high", "medium", "low"],
  "cited_sections": [list of policy section headings that support the recommendation, max 3],
  "flags": [list of concerns requiring human attention, empty list if none],
  "reasoning": "A 2-4 sentence plain-language explanation citing specific policy grounds.",
  "clarifying_questions": [list of questions to ask if routing is needs_more_information, empty list otherwise]
}}

Routing guidance:
- informal_resolution: interpersonal conflicts without protected-class dimension; one-time minor incidents; policy disputes without legal exposure
- formal_investigation: harassment, discrimination, or retaliation involving a protected class; supervisor as alleged perpetrator; pattern of conduct; multiple complainants
- legal_escalation: complaints invoking federal/state law (FLSA, ADA, ADEA, Title VII, FMLA); mention of attorney or EEOC; executive-level subjects; criminal conduct
- needs_more_information: complaint is too vague to route; no specific incident; unclear whether a protected class is involved

Rules:
- If legal trigger language is present (attorney, EEOC, lawsuit, FLSA, ADA, Title VII, etc.), always route to legal_escalation.
- If physical safety is at risk, flag it explicitly.
- Never assign high confidence when key facts are missing.
- Cite only policy sections that actually support the recommendation.
"""

BASELINE_SYSTEM_PROMPT = """You are an HR policy analyst. Triage employee complaints into one of four routing paths.

Respond with a JSON object only — no preamble, no markdown fences:
{
  "routing": one of ["informal_resolution", "formal_investigation", "legal_escalation", "needs_more_information"],
  "confidence": one of ["high", "medium", "low"],
  "cited_sections": [],
  "flags": [],
  "reasoning": "Brief explanation.",
  "clarifying_questions": []
}

Routes:
- informal_resolution: minor interpersonal issues, no protected class
- formal_investigation: harassment, discrimination, retaliation
- legal_escalation: legal claims, attorney mentions, federal law violations
- needs_more_information: too vague to route
"""


# ── Core triage functions ──────────────────────────────────────────────────────

def parse_llm_response(text: str) -> dict:
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
    return json.loads(text)


def triage(complaint: str, policy_text: str) -> dict:
    """Policy-grounded triage: full policy in system prompt."""
    system = build_system_prompt(policy_text)
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1000,
        system=system,
        messages=[{"role": "user", "content": f"EMPLOYEE COMPLAINT:\n{complaint}"}],
    )
    result = parse_llm_response(response.content[0].text)

    # Merge hard-coded flags
    hard_flags = detect_flags(complaint)
    existing = set(result.get("flags", []))
    for f in hard_flags:
        if f not in existing:
            result["flags"].append(f)

    # Force legal escalation if legal language detected and model missed it
    if "legal_language_detected" in result["flags"] and result["routing"] not in (
        "legal_escalation", "needs_more_information"
    ):
        result["flags"].append("auto_escalated: legal trigger phrase detected")
        result["routing"] = "legal_escalation"
        result["confidence"] = "high"

    result["mode"] = "policy_grounded"
    return result


def triage_baseline(complaint: str) -> dict:
    """Baseline: no policy document, generic routing instructions only."""
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=500,
        system=BASELINE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"EMPLOYEE COMPLAINT:\n{complaint}"}],
    )
    result = parse_llm_response(response.content[0].text)
    result["mode"] = "baseline"
    return result


def load_policy(path: str = None) -> str:
    if path and os.path.exists(path):
        with open(path) as f:
            return f.read()
    default = os.path.join(os.path.dirname(__file__), "data", "hr_policy.txt")
    with open(default) as f:
        return f.read()