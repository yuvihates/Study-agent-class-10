
import streamlit as st
import os
from openai import OpenAI

st.set_page_config(
    page_title="Class 10 Study Agent",
    page_icon="📚",
    layout="centered"
)

st.title("📚 Class 10 Study Agent")
st.caption("Your AI-powered CBSE academic assistant")

st.divider()

subjects = {
    "Mathematics": [
        "Real Numbers", "Polynomials", "Pair of Linear Equations",
        "Quadratic Equations", "Arithmetic Progressions",
        "Triangles", "Coordinate Geometry", "Trigonometry",
        "Circles", "Areas Related to Circles", "Statistics",
        "Probability"
    ],
    "Science": [
        "Chemical Reactions and Equations", "Acids, Bases and Salts",
        "Metals and Non-metals", "Carbon and its Compounds",
        "Life Processes", "Control and Coordination",
        "How do Organisms Reproduce?", "Heredity",
        "Light", "The Human Eye", "Electricity",
        "Magnetic Effects of Electric Current"
    ],
    "Social Science": [
        "History", "Geography", "Political Science", "Economics"
    ],
    "English": [
        "Reading", "Writing", "Grammar", "Literature"
    ],
    "Hindi": [
        "Reading", "Writing", "Grammar", "Literature"
    ]
}

subject = st.selectbox(
    "Choose your subject",
    list(subjects.keys())
)

chapter = st.selectbox(
    "Choose your chapter",
    subjects[subject]
)

mode = st.selectbox(
    "Choose study mode",
    [
        "Explain a concept",
        "Solve a question",
        "Practice questions",
        "Revision notes",
        "Test my understanding"
    ]
)

st.divider()

question = st.text_area(
    "What do you want to study?",
    placeholder="Enter your question here..."
)

if st.button("Generate Answer", type="primary"):
    if not question.strip():
        st.warning("Please enter a question first.")
    else:
        try:
            api_key = st.secrets.get(
                "OPENAI_API_KEY",
                os.getenv("OPENAI_API_KEY", "")
            )
        except Exception:
            api_key = os.getenv("OPENAI_API_KEY", "")

        if not api_key:
            st.error(
                "AI is not configured yet. "
                "The developer needs to add an API key."
            )
        else:
            try:
                client = OpenAI(api_key=api_key)

                with st.spinner("Your Study Agent is thinking..."):
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "You are an educational AI tutor "
                                    "for CBSE Class 10 students. "
                                    "Explain concepts clearly, use "
                                    "appropriate NCERT terminology, "
                                    "show mathematical steps, and "
                                    "adapt explanations to the "
                                    "student's level. Never invent "
                                    "NCERT facts."
                                )
                            },
                            {
                                "role": "user",
                                "content": (
                                    f"Subject: {subject}\n"
                                    f"Chapter: {chapter}\n"
                                    f"Mode: {mode}\n"
                                    f"Question: {question}"
                                )
                            }
                        ]
                    )

                st.subheader("Study Agent's Answer")
                st.markdown(
                    response.choices[0].message.content
                )

            except Exception as e:
                st.error(f"Something went wrong: {e}")

st.divider()
st.caption("Class 10 Study Agent | Open Source Project")
