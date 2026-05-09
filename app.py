"""
app.py — Streamlit UI for the HR Complaint Triage Assistant.

Run with:
    streamlit run app.py
"""

import streamlit as st
from triage import triage, triage_baseline, load_policy

st.set_page_config(
    page_title="HR Complaint Triage Assistant",
    page_icon="🛡️",
    layout="wide",
)

st.markdown("""
<style>
.routing-card { padding: 1.2rem 1.5rem; border-radius: 10px; margin-bottom: 1rem; }
.flag-pill { display: inline-block; background: #fff3cd; color: #856404; border: 1px solid #ffc107; border-radius: 20px; padding: 3px 12px; font-size: 0.82rem; margin: 3px 3px 3px 0; }
.section-chip { display: inline-block; background: #e8f0fe; color: #1a56db; border-radius: 6px; padding: 3px 10px; font-size: 0.8rem; margin: 3px 3px 3px 0; }
.disclaimer { font-size: 0.78rem; color: #6c757d; border-top: 1px solid #dee2e6; padding-top: 0.75rem; margin-top: 1rem; }
</style>
""", unsafe_allow_html=True)

ROUTING_META = {
    "informal_resolution": {"label": "Informal Resolution", "icon": "💬", "color": "#d1fae5", "border": "#10b981", "text": "#065f46", "desc": "Handle through facilitated conversation or mediation."},
    "formal_investigation": {"label": "Formal Investigation", "icon": "📋", "color": "#dbeafe", "border": "#3b82f6", "text": "#1e3a8a", "desc": "Open a formal HR investigation per policy Section 3.0."},
    "legal_escalation": {"label": "Legal Escalation", "icon": "⚖️", "color": "#fee2e2", "border": "#ef4444", "text": "#7f1d1d", "desc": "Notify General Counsel within 24 hours. Do not commit to findings."},
    "needs_more_information": {"label": "Needs More Information", "icon": "❓", "color": "#fef9c3", "border": "#eab308", "text": "#713f12", "desc": "Cannot route until additional facts are gathered."},
}
CONFIDENCE_META = {"high": ("🟢", "High"), "medium": ("🟡", "Medium"), "low": ("🔴", "Low")}


def render_result_card(result: dict, label: str = ""):
    routing = result.get("routing", "needs_more_information")
    meta = ROUTING_META.get(routing, ROUTING_META["needs_more_information"])
    conf_icon, conf_label = CONFIDENCE_META.get(result.get("confidence", "low"), ("⬜", "Unknown"))

    if label:
        st.markdown(f"#### {label}")

    st.markdown(
        f'<div class="routing-card" style="background:{meta["color"]};border-left:4px solid {meta["border"]};">'
        f'<div style="font-size:1.4rem;font-weight:700;color:{meta["text"]};">{meta["icon"]} {meta["label"]}</div>'
        f'<div style="color:{meta["text"]};font-size:0.9rem;margin-top:4px;">{meta["desc"]}</div></div>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Confidence:** {conf_icon} {conf_label}")
    with col2:
        mode_label = "Policy-grounded" if result.get("mode") == "policy_grounded" else "Baseline (no policy)"
        st.markdown(f"**Mode:** {mode_label}")

    flags = result.get("flags", [])
    if flags:
        st.markdown("**⚠️ Flags requiring human attention:**")
        st.markdown(" ".join(f'<span class="flag-pill">🚩 {f}</span>' for f in flags), unsafe_allow_html=True)

    st.markdown("**Reasoning:**")
    st.info(result.get("reasoning", "No reasoning provided."))

    cited = result.get("cited_sections", [])
    if cited:
        with st.expander("📖 Cited policy sections", expanded=False):
            st.markdown(" ".join(f'<span class="section-chip">{s}</span>' for s in cited), unsafe_allow_html=True)

    questions = result.get("clarifying_questions", [])
    if questions:
        with st.expander("❓ Clarifying questions to ask", expanded=True):
            for i, q in enumerate(questions, 1):
                st.markdown(f"{i}. {q}")

    st.markdown(
        '<p class="disclaimer">⚠️ This recommendation is for informational purposes only and requires '
        'HR professional review before action is taken. Do not submit real employee names, '
        'identifying information, or real incident details.</p>',
        unsafe_allow_html=True,
    )


with st.sidebar:
    st.title("🛡️ HR Triage Assistant")
    st.markdown("Decision support for HR complaint routing.")
    st.divider()

    st.markdown("**Policy document**")
    uploaded_policy = st.file_uploader("Upload your HR policy (txt or md)", type=["txt", "md"], help="Leave blank to use the built-in sample policy.")
    if uploaded_policy:
        policy_text = uploaded_policy.read().decode("utf-8")
        st.success(f"Using: {uploaded_policy.name}")
    else:
        policy_text = load_policy()
        st.caption("Using built-in sample HR policy.")

    st.divider()
    show_baseline = st.checkbox("Compare with baseline", value=False, help="Also run a prompt-only version with no policy and show both side by side.")
    st.divider()
    st.caption("Complaints are analyzed against the full HR policy document in a single prompt. Course project — synthetic data only.")


st.title("HR Complaint Triage Assistant")
st.markdown("Paste an employee complaint below. The system will recommend a routing path, cite relevant policy sections, and flag any concerns requiring human attention.")

examples = {
    "Harassment by manager": "My manager has made repeated comments about my appearance over the past three months. Last week he told me in front of the team that I looked 'too distracting.' I have asked him to stop and he has not. Two coworkers witnessed this.",
    "Unpaid overtime (FLSA)": "I have not been paid for approximately 12 hours of overtime I worked last month. My manager told me to stay late but said not to log the extra hours because 'we are over budget.' I am an hourly employee. This has happened twice in the past 6 weeks.",
    "Vague complaint": "I feel like I am being treated unfairly compared to my coworkers and it is affecting my ability to do my job. My manager gives better assignments to other people and I do not know why.",
    "Attorney / EEOC notice": "I have retained an attorney and intend to file an EEOC charge regarding the discriminatory treatment I have experienced based on my race over the past year. I am providing this notice to HR as a formality before my attorney contacts the company.",
    "Mediation requested": "My manager and I have a difficult working relationship. We disagree on priorities and communication styles. I think he micromanages me and does not trust my judgment. I would like HR to help mediate.",
}

with st.expander("📝 Load an example complaint", expanded=False):
    cols = st.columns(len(examples))
    for col, (label, text) in zip(cols, examples.items()):
        if col.button(label, use_container_width=True):
            st.session_state["complaint_text"] = text

if "complaint_text" not in st.session_state:
    st.session_state["complaint_text"] = ""

complaint_text = st.text_area(
    "Employee complaint",
    value=st.session_state["complaint_text"],
    height=180,
    placeholder="Paste or type the complaint here...",
)

col_submit, col_clear = st.columns([1, 5])
with col_submit:
    submitted = st.button("Analyze complaint", type="primary", use_container_width=True)
with col_clear:
    if st.button("Clear"):
        st.session_state["complaint_text"] = ""
        st.rerun()

if submitted:
    complaint = complaint_text.strip()
    if not complaint:
        st.warning("Please enter a complaint before submitting.")
    elif len(complaint) < 20:
        st.warning("Complaint is too short to analyze. Please provide more detail.")
    else:
        if show_baseline:
            col_left, col_right = st.columns(2)
            with col_left:
                with st.spinner("Running policy-grounded triage..."):
                    try:
                        render_result_card(triage(complaint, policy_text), "Policy-grounded")
                    except Exception as e:
                        st.error(f"Triage failed: {e}")
            with col_right:
                with st.spinner("Running baseline triage..."):
                    try:
                        render_result_card(triage_baseline(complaint), "Baseline (no policy)")
                    except Exception as e:
                        st.error(f"Baseline failed: {e}")
        else:
            with st.spinner("Analyzing complaint against policy..."):
                try:
                    render_result_card(triage(complaint, policy_text))
                except Exception as e:
                    st.error(f"Triage failed: {e}")
                    st.info("Make sure your ANTHROPIC_API_KEY environment variable is set.")

st.divider()
st.caption("HR Complaint Triage Assistant · Course project · Synthetic data only")