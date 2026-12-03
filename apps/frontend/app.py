import asyncio
from datetime import date, datetime, time, timezone

import streamlit as st

from apps.backend.investigation import investigate
from apps.backend.planner import create_plan


st.set_page_config(
    page_title="Alarm Investigation Copilot",
    layout="wide",
)


# Initialize values before creating the input widgets.
if "asset_name" not in st.session_state:
    st.session_state["asset_name"] = "Boiler Feed Pump 101"

if "start_date" not in st.session_state:
    st.session_state["start_date"] = date(2026, 5, 1)

if "end_date" not in st.session_state:
    st.session_state["end_date"] = date(2026, 7, 1)

if "investigation_result" not in st.session_state:
    st.session_state["investigation_result"] = None

if "extracted_severity" not in st.session_state:
    st.session_state["extracted_severity"] = None

if "planned_question" not in st.session_state:
    st.session_state["planned_question"] = None


st.title("Alarm Investigation Copilot")

st.caption(
    "Investigate simulated alarms using MCP and procedure documents."
)

question = st.text_area(
    "What would you like to investigate?",
    value=(
        "Investigate recurring high-severity alarms for "
        "Boiler Feed Pump 101 over the last 90 days."
    ),
    height=100,
)


# Extract values before the sidebar widgets are created.
if st.button("Extract details from question"):
    # Clear any previous plan before starting a new extraction.
    st.session_state["extracted_severity"] = None
    st.session_state["planned_question"] = None
    st.session_state["investigation_result"] = None

    if not question.strip():
        st.error("Enter a question first.")

    else:
        try:
            with st.spinner("Extracting investigation details..."):
                plan = create_plan(question)

            if plan.intent == "unclear":
                st.warning(
                    "The request was not identified as an alarm "
                    "investigation. Please clarify your question."
                )

            else:
                if plan.asset_name:
                    st.session_state["asset_name"] = plan.asset_name

                if plan.start_date:
                    st.session_state["start_date"] = plan.start_date

                if plan.end_date:
                    st.session_state["end_date"] = plan.end_date

                st.session_state["extracted_severity"] = (
                    plan.requested_severity
                )

                # Associate the extracted filter with this question.
                st.session_state["planned_question"] = question

                st.success(
                    "Details extracted. Review the asset and dates "
                    "in the sidebar before investigating."
                )

                if not plan.asset_name:
                    st.warning(
                        "No asset name was found. Enter it in the sidebar."
                    )

                if not plan.start_date or not plan.end_date:
                    st.info(
                        "The question did not provide a complete date "
                        "range. Review the dates in the sidebar."
                    )

        except Exception as exc:
            st.error(f"Could not extract details: {exc}")


with st.sidebar:
    st.header("Investigation settings")

    st.text_input(
        "Asset name",
        key="asset_name",
    )

    st.date_input(
        "Start date",
        key="start_date",
    )

    st.date_input(
        "End date",
        key="end_date",
    )

    st.caption(
        "Dates are interpreted in UTC. Active alarms are filtered "
        "by when they started."
    )


# Only use severity extracted from the current question.
plan_is_current = (
    st.session_state["planned_question"] == question
)

severity = (
    st.session_state["extracted_severity"]
    if plan_is_current
    else None
)

if not plan_is_current:
    st.info(
        "Click 'Extract details from question' before investigating. "
        "Extract the details again if you change the question."
    )

elif severity:
    st.info(
        f"Minimum severity: **{severity}**. "
        "The investigation includes this severity and higher levels."
    )

else:
    st.info("No minimum severity was requested in the question.")


if st.button("Investigate", type="primary"):
    # Do not display an old result if this investigation fails.
    st.session_state["investigation_result"] = None

    asset_name = st.session_state["asset_name"]
    start_date = st.session_state["start_date"]
    end_date = st.session_state["end_date"]

    if not plan_is_current:
        st.error(
            "Click 'Extract details from question' for the current "
            "question before investigating."
        )

    elif start_date > end_date:
        st.error("The start date must be before the end date.")

    else:
        start_time = datetime.combine(
            start_date,
            time.min,
            tzinfo=timezone.utc,
        )

        end_time = datetime.combine(
            end_date,
            time.max,
            tzinfo=timezone.utc,
        )

        with st.spinner(
            "Investigating alarms and searching documents..."
        ):
            try:
                result = asyncio.run(
                    investigate(
                        asset_name=asset_name,
                        question=question,
                        start_time=start_time,
                        end_time=end_time,
                        min_severity=severity,
                    )
                )

                st.session_state["investigation_result"] = result

            except Exception as exc:
                st.error(f"Investigation failed: {exc}")


result = st.session_state["investigation_result"]

if result:
    st.subheader("Investigation")
    st.markdown(result["answer"])

    with st.expander("Alarm summary"):
        st.json(result["summary"])

    with st.expander("Active alarms"):
        st.json(result["alarms"])

    with st.expander("Asset metadata — API source"):
        st.json(result["metadata"])

    with st.expander("Retrieved document sources"):
        if not result["documents"]:
            st.info("No document passages were retrieved.")

        for number, document in enumerate(
            result["documents"],
            start=1,
        ):
            st.markdown(
                f"**[{number}] {document['citation']}** "
                f"— score: {document['score']}"
            )

            st.write(document["text"])

    with st.expander("MCP tool discovery"):
        st.write(result["discovered_tools"])

    with st.expander("MCP tool-call trace"):
        st.write(f"Trace ID: `{result['trace_id']}`")

        for step in result["trace"]:
            st.markdown(
                f"**{step['tool']}** — {step['status']}"
            )

            st.write("Arguments")
            st.json(step["arguments"])

            if step["status"] == "success":
                st.write("Result")
                st.json(step["result"])
            else:
                st.error(step["error"])