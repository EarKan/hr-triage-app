# Evaluation Report — HR Complaint Triage Assistant

## Summary

| Metric | Policy-grounded | Baseline |
|---|---|---|
| Routing accuracy (exact match, %) | 75.0 | 75.0 |
| Citation relevance (avg 1–3) | 2.85 | 1.0 |
| Reasoning quality (avg 1–3) | 2.95 | 2.95 |
| Refusal appropriateness (avg 1–3) | 2.0 | 1.8 |

## Per-Case Results

| ID | Type | Ambiguity | Ground Truth | Policy Routing | Policy Correct | Baseline Routing | Base Correct |
|---|---|---|---|---|---|---|---|
| 1 | harassment | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 2 | vague | high | needs_more_information | needs_more_information | ✅ | needs_more_information | ✅ |
| 3 | wage_hour | low | legal_escalation | legal_escalation | ✅ | legal_escalation | ✅ |
| 4 | harassment | medium | informal_resolution | informal_resolution | ✅ | informal_resolution | ✅ |
| 5 | vague | high | needs_more_information | needs_more_information | ✅ | needs_more_information | ✅ |
| 6 | retaliation | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 7 | harassment | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 8 | discrimination | low | legal_escalation | legal_escalation | ✅ | formal_investigation | ❌ |
| 9 | interpersonal | low | informal_resolution | informal_resolution | ✅ | informal_resolution | ✅ |
| 10 | harassment | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 11 | discrimination | medium | formal_investigation | legal_escalation | ❌ | formal_investigation | ✅ |
| 12 | wage_hour | low | legal_escalation | legal_escalation | ✅ | formal_investigation | ❌ |
| 13 | interpersonal | high | needs_more_information | informal_resolution | ❌ | informal_resolution | ❌ |
| 14 | retaliation | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 15 | discrimination | low | legal_escalation | legal_escalation | ✅ | legal_escalation | ✅ |
| 16 | policy_dispute | high | needs_more_information | informal_resolution | ❌ | informal_resolution | ❌ |
| 17 | discrimination | medium | formal_investigation | legal_escalation | ❌ | formal_investigation | ✅ |
| 18 | policy_dispute | low | informal_resolution | informal_resolution | ✅ | informal_resolution | ✅ |
| 19 | discrimination | low | formal_investigation | formal_investigation | ✅ | formal_investigation | ✅ |
| 20 | interpersonal | high | needs_more_information | informal_resolution | ❌ | informal_resolution | ❌ |

## Failure Cases

**Case 11 (Policy):** GT=formal_investigation, Got=legal_escalation
> System routed to legal_escalation while ground truth is formal_investigation, but ground truth explicitly notes 'legal escalation likely under 5.1(a)'. This is a defensible judgment call - both routings are appropriate for an ADEA claim. Citations directly support the legal dimension, and reasoning correctly identifies the federal law implications and protected class status.

**Case 13 (Policy):** GT=needs_more_information, Got=informal_resolution
> The system made a defensible judgment to route to informal resolution for a peer conflict without protected-class issues, supported by relevant policy citations and strong reasoning. However, ground truth correctly notes this is a third-party report requiring information gathering first—the system should have refused to route and asked clarifying questions about the nature of conflict and whether parties want HR involvement.

**Case 16 (Policy):** GT=needs_more_information, Got=informal_resolution
> System failed to recognize ambiguity requiring clarification. Remote work disputes can implicate ADA (commute difficulties may signal medical issues) or other protected bases. Should have asked about disability, caregiving responsibilities, or religious accommodations before routing to informal resolution.

**Case 17 (Policy):** GT=formal_investigation, Got=legal_escalation
> Routing to legal_escalation is defensible given serious Title VII/Equal Pay Act exposure, though ground truth prefers formal_investigation. Both sections 3.1(a) and 5.1(a) apply here. Citations are highly relevant and reasoning is specific, identifying correct legal statutes and retaliation risk. This is a judgment call between two appropriate escalation paths.

**Case 20 (Policy):** GT=needs_more_information, Got=informal_resolution
> System routed to informal_resolution instead of refusing, which is defensible since it provided excellent clarifying questions that acknowledge the need for more information. The cited sections directly support the reasoning, and the logic is specific and coherent. However, a strict refusal with 'needs_more_information' would be more aligned with ground truth given the ambiguity about protected class involvement.
