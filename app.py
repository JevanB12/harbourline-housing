"""Harbourline Policy Assistant: Streamlit chat app.

Run with:  streamlit run app.py
"""

import streamlit as st

from assistant import answer
from config import MODEL_ID
from guardrails import check_personal_data

st.set_page_config(page_title="Harbourline Policy Assistant")
st.title("Harbourline Policy Assistant")
st.caption("Training project with a fictional organisation. Never enter real tenant details.")

with st.sidebar:
    st.markdown(f"**Model:** `{MODEL_ID or 'not set'}`")
    if st.button("Clear conversation"):
        st.session_state.messages = []

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask a policy question")

if question:
    warnings = check_personal_data(question)
    if warnings:
        # TODO (Build Lead): agree with your team what should happen here.
        # At the moment the question is not sent and the adviser sees why.
        st.warning("This question was not sent because it may contain tenant personal data:")
        for warning in warnings:
            st.markdown(f"- {warning}")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            result = answer(question, history=st.session_state.messages[:-1])
        except Exception as error:  # show any failure in the app rather than crashing
            st.session_state.messages.pop()
            st.error(f"The model call failed: {error}")
            st.stop()

        st.markdown(result.text)
        with st.expander("Call details"):
            st.write(
                {
                    "model": result.model,
                    "latency (s)": result.latency_s,
                    "prompt tokens": result.prompt_tokens,
                    "completion tokens": result.completion_tokens,
                    "cost (credits)": result.cost,
                }
            )

    st.session_state.messages.append({"role": "assistant", "content": result.text})
