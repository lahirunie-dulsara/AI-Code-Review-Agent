"""Streamlit interface for repository reviews, report downloads, and follow-ups."""
from __future__ import annotations
import uuid
import streamlit as st
from agents.graph import build_review_graph
from config.settings import settings
from services.followup_service import answer_followup
from services.report_generator import redact_sensitive_text, render_json_report, render_markdown_report
from tools.repository_loader import RepositoryError, load_repository


@st.cache_resource
def _workflow():
    """Reuse one checkpointer-backed graph for the Streamlit process."""
    return build_review_graph()

def _clear_approvals() -> None:
    for key in list(st.session_state):
        if str(key).startswith("approve_fix_"):
            del st.session_state[key]

def _severity_summary(findings) -> None:
    labels = ["Critical", "High", "Medium", "Low", "Informational"]
    counts = {label: sum(item.severity.value == label for item in findings) for label in labels}
    columns = st.columns(len(labels))
    for column, label in zip(columns, labels):
        column.metric(label, counts[label])

def _render_findings(findings, approved_ids: set[str]) -> None:
    if not findings:
        st.info("No source-backed findings were verified.")
        return
    for finding in findings:
        with st.expander(f"{finding.severity.value} ? {finding.title} ? {finding.file_path}:{finding.line_start}"):
            st.caption(f"{finding.category} ? confidence {finding.confidence:.0%} ? {finding.verification_status.value}")
            st.text(redact_sensitive_text(finding.description))
            st.markdown("**Why it matters**")
            st.text(redact_sensitive_text(finding.why_it_is_a_problem))
            st.markdown("**Evidence**")
            st.code(redact_sensitive_text(finding.code_snippet), language="python")
            st.markdown("**Suggested fix**")
            st.text(redact_sensitive_text(finding.suggested_fix))
            key = f"approve_fix_{finding.finding_id}"
            approved = st.checkbox("Approve this suggested fix for the report", key=key)
            if approved:
                approved_ids.add(finding.finding_id)
                st.caption("Approval recorded. No repository files were changed.")

def _render_report(state: dict) -> None:
    repository = state["repository"]
    st.header("Repository overview")
    st.caption(f"{repository.display_name} ? {len(repository.files)} Python files ? {repository.total_bytes:,} source bytes")
    st.text(state.get("repository_overview", ""))
    st.subheader("Findings by severity")
    findings = state.get("verified_findings", [])
    _severity_summary(findings)
    st.subheader("Review summary")
    st.text(state.get("review_summary", "No AI summary available; inspect static findings below."))
    approved_ids = st.session_state.setdefault("approved_finding_ids", set())
    approved_ids.clear()
    st.subheader("Detailed findings")
    _render_findings(findings, approved_ids)
    st.subheader("Analysis tools")
    results = state.get("tool_results", {})
    if results:
        st.dataframe([{"Tool": name, "Status": result.status, "Findings": len(result.findings), "Errors": "; ".join(result.errors)} for name, result in results.items()], hide_index=True, use_container_width=True)
    else:
        st.caption("No static analyzers were selected.")
    if state.get("errors"):
        with st.expander("Workflow notes"):
            for error in state["errors"]:
                st.text(error)
    thread = st.session_state.get("review_thread_id", "review")
    markdown = render_markdown_report(state, approved_ids)
    json_text = render_json_report(state, approved_ids)
    left, right = st.columns(2)
    left.download_button("Download Markdown report", markdown, file_name=f"code-review-{thread[:8]}.md", mime="text/markdown", key=f"download_md_{thread}")
    right.download_button("Download JSON report", json_text, file_name=f"code-review-{thread[:8]}.json", mime="application/json", key=f"download_json_{thread}")

def _render_followup(workflow, state: dict, thread_id: str) -> None:
    st.header("Ask about this review")
    run_config = {"configurable": {"thread_id": thread_id}}
    snapshot = workflow.get_state(run_config)
    history = list(snapshot.values.get("conversation_context", []))
    for message in history:
        role = message.get("role", "assistant")
        if role not in {"user", "assistant"}:
            continue
        with st.chat_message(role):
            st.markdown(message.get("content", ""))
    with st.form("followup_form", clear_on_submit=True):
        question = st.text_input("Question", max_chars=4000, key="followup_question")
        submitted = st.form_submit_button("Ask")
    if submitted and question.strip():
        try:
            with st.spinner("Preparing a grounded answer?"):
                answer = answer_followup(question, state, history)
                new_turn = [{"role": "user", "content": question.strip()}, {"role": "assistant", "content": answer}]
                workflow.update_state(run_config, {"conversation_context": new_turn})
            st.rerun()
        except Exception as exc:
            st.error(f"Follow-up answer failed ({type(exc).__name__}). Check the model endpoint and try again.")

def main() -> None:
    st.set_page_config(page_title="AI Code Review Agent", page_icon="??", layout="wide")
    st.title("AI Code Review Agent")
    st.write("Review Python repositories with deterministic static analysis and an evidence-checking LangGraph workflow.")
    with st.form("review_form"):
        location = st.text_input("Public GitHub URL or local repository directory", placeholder="https://github.com/owner/repository or D:\\projects\\repo", key="repository_location")
        submitted = st.form_submit_button("Start review", type="primary")
    if submitted:
        _clear_approvals()
        st.session_state["approved_finding_ids"] = set()
        try:
            with st.status("Loading repository?", expanded=True) as status:
                repository = load_repository(location, max_files=settings.max_files, max_file_bytes=settings.max_file_bytes, max_total_bytes=settings.max_total_bytes, timeout=settings.clone_timeout_seconds)
                workflow = _workflow()
                thread_id = uuid.uuid4().hex
                run_config = {"configurable": {"thread_id": thread_id}}
                status.update(label="Running review workflow?", state="running")
                for event in workflow.stream({"repository": repository, "review_id": thread_id}, run_config, stream_mode="updates"):
                    for node_name in event:
                        status.write(f"Completed: {node_name.replace('_', ' ').title()}")
                state = dict(workflow.get_state(run_config).values)
                status.update(label="Review complete", state="complete", expanded=False)
            st.session_state["review_result"] = state
            st.session_state["review_thread_id"] = thread_id
        except (RepositoryError, OSError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Review failed ({type(exc).__name__}). Check Git availability, model settings, and workflow dependencies.")
    state = st.session_state.get("review_result")
    if state:
        _render_report(state)
        _render_followup(_workflow(), state, st.session_state["review_thread_id"])

if __name__ == "__main__":
    main()
