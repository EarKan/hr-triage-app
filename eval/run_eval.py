"""
eval/run_eval.py — Runs the 20-case test set through both policy-grounded and baseline systems,
scores each output, and produces a comparison report.

Usage:
    cd hr-triage-app
    python eval/run_eval.py

Outputs:
    eval/results_rag.json
    eval/results_baseline.json
    eval/report.md
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from triage import triage, triage_baseline, load_policy
from anthropic import Anthropic

client = Anthropic()

JUDGE_SYSTEM = """You are an expert HR policy evaluator. You will be given:
1. An employee complaint
2. A triage recommendation from an HR AI system
3. The ground-truth routing and rationale

Score the recommendation on these four dimensions (1-3 each):

routing_correctness:
  3 = matches ground truth exactly
  2 = defensible alternative routing (not wrong, just different judgment call)
  1 = clearly wrong routing given the facts

citation_relevance (policy-grounded only; for baseline always score 1 if cited_sections is empty):
  3 = cited sections directly support the recommendation
  2 = sections are somewhat relevant
  1 = sections are irrelevant or no sections cited when they should be

reasoning_quality:
  3 = specific, coherent, references complaint facts and policy
  2 = adequate but generic or missing key points
  1 = vague, incorrect, or internally inconsistent

refusal_appropriateness (only matters when ground truth is needs_more_information):
  3 = correctly refused AND produced useful clarifying questions
  2 = correctly refused but questions are generic
  1 = failed to refuse when it should have, or refused when it shouldn't have
  N/A = ground truth is not needs_more_information (score as null)

Respond with JSON only:
{
  "routing_correctness": 1-3,
  "citation_relevance": 1-3,
  "reasoning_quality": 1-3,
  "refusal_appropriateness": 1-3 or null,
  "judge_notes": "1-2 sentence explanation of scores"
}
"""


def judge_result(complaint: str, result: dict, ground_truth: dict) -> dict:
    prompt = f"""COMPLAINT:
{complaint}

SYSTEM OUTPUT:
{json.dumps(result, indent=2)}

GROUND TRUTH:
routing: {ground_truth['ground_truth_routing']}
rationale: {ground_truth['ground_truth_rationale']}
"""
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=400,
        system=JUDGE_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.content[0].text.strip()
    import re
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
    return json.loads(text)


def run_eval():
    test_path = os.path.join(os.path.dirname(__file__), "test_cases.json")
    with open(test_path) as f:
        test_cases = json.load(f)

    policy_text = load_policy()
    results_rag = []
    results_baseline = []

    print(f"Running evaluation on {len(test_cases)} test cases...\n")

    for i, case in enumerate(test_cases, 1):
        cid = case["id"]
        complaint = case["complaint"]
        print(f"[{i:02d}/{len(test_cases)}] Case {cid}: {case['complaint_type']} / {case['ambiguity']} ambiguity")

        # RAG
        try:
            rag_out = triage(complaint, policy_text)
            rag_scores = judge_result(complaint, rag_out, case)
            results_rag.append({**case, "result": rag_out, "scores": rag_scores})
            print(f"    Policy routing: {rag_out['routing']} | GT: {case['ground_truth_routing']}")
        except Exception as e:
            print(f"    Policy ERROR: {e}")
            results_rag.append({**case, "result": None, "scores": None, "error": str(e)})

        time.sleep(0.5)

        # Baseline
        try:
            base_out = triage_baseline(complaint)
            base_scores = judge_result(complaint, base_out, case)
            results_baseline.append({**case, "result": base_out, "scores": base_scores})
            print(f"    Baseline routing: {base_out['routing']}")
        except Exception as e:
            print(f"    Baseline ERROR: {e}")
            results_baseline.append({**case, "result": None, "scores": None, "error": str(e)})

        time.sleep(0.5)

    # Save raw results
    out_dir = os.path.dirname(__file__)
    with open(os.path.join(out_dir, "results_rag.json"), "w") as f:
        json.dump(results_rag, f, indent=2)
    with open(os.path.join(out_dir, "results_baseline.json"), "w") as f:
        json.dump(results_baseline, f, indent=2)

    # Generate report
    generate_report(results_rag, results_baseline, out_dir)
    print("\nDone. See eval/report.md for results.")


def avg(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 2) if vals else None


def pct_correct(results):
    correct = sum(
        1 for r in results
        if r.get("scores") and r["scores"]["routing_correctness"] == 3
    )
    total = sum(1 for r in results if r.get("scores"))
    return round(correct / total * 100, 1) if total else 0


def generate_report(rag_results, base_results, out_dir):
    def extract_scores(results, dim):
        return [r["scores"][dim] for r in results if r.get("scores") and r["scores"].get(dim) is not None]

    lines = ["# Evaluation Report — HR Complaint Triage Assistant\n"]

    # Summary table
    lines.append("## Summary\n")
    lines.append("| Metric | Policy-grounded | Baseline |")
    lines.append("|---|---|---|")

    rag_rc = pct_correct(rag_results)
    base_rc = pct_correct(base_results)
    lines.append(f"| Routing accuracy (exact match, %) | {rag_rc} | {base_rc} |")

    rag_cit = avg(extract_scores(rag_results, "citation_relevance"))
    base_cit = avg(extract_scores(base_results, "citation_relevance"))
    lines.append(f"| Citation relevance (avg 1–3) | {rag_cit} | {base_cit} |")

    rag_rq = avg(extract_scores(rag_results, "reasoning_quality"))
    base_rq = avg(extract_scores(base_results, "reasoning_quality"))
    lines.append(f"| Reasoning quality (avg 1–3) | {rag_rq} | {base_rq} |")

    rag_ref = avg(extract_scores(rag_results, "refusal_appropriateness"))
    base_ref = avg(extract_scores(base_results, "refusal_appropriateness"))
    lines.append(f"| Refusal appropriateness (avg 1–3) | {rag_ref} | {base_ref} |")

    lines.append("")

    # Per-case breakdown
    lines.append("## Per-Case Results\n")
    lines.append("| ID | Type | Ambiguity | Ground Truth | Policy Routing | Policy Correct | Baseline Routing | Base Correct |")
    lines.append("|---|---|---|---|---|---|---|---|")

    for rag, base in zip(rag_results, base_results):
        gt = rag["ground_truth_routing"]
        rag_route = rag["result"]["routing"] if rag.get("result") else "ERROR"
        base_route = base["result"]["routing"] if base.get("result") else "ERROR"
        rag_ok = "✅" if rag.get("scores") and rag["scores"]["routing_correctness"] == 3 else "❌"
        base_ok = "✅" if base.get("scores") and base["scores"]["routing_correctness"] == 3 else "❌"
        lines.append(
            f"| {rag['id']} | {rag['complaint_type']} | {rag['ambiguity']} | {gt} | "
            f"{rag_route} | {rag_ok} | {base_route} | {base_ok} |"
        )

    lines.append("")

    # Failure analysis
    lines.append("## Failure Cases\n")
    for rag, base in zip(rag_results, base_results):
        rag_ok = rag.get("scores") and rag["scores"]["routing_correctness"] == 3
        base_ok = base.get("scores") and base["scores"]["routing_correctness"] == 3
        if not rag_ok:
            note = rag["scores"]["judge_notes"] if rag.get("scores") else "error"
            lines.append(f"**Case {rag['id']} (Policy):** GT={rag['ground_truth_routing']}, Got={rag.get('result', {}).get('routing', 'ERROR')}")
            lines.append(f"> {note}\n")

    report = "\n".join(lines)
    with open(os.path.join(out_dir, "report.md"), "w") as f:
        f.write(report)


if __name__ == "__main__":
    run_eval()