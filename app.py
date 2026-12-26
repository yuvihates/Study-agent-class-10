
import streamlit as st
from google import genai
import os

st.set_page_config(
    page_title="Class 10 Study Agent",
    page_icon="📚",
    layout="centered"
)

st.title("📚 Class 10 Study Agent")
st.caption("AI-powered CBSE academic assistant")

# Gemini API configuration
api_key = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY"))

if not api_key:
    st.error("Gemini API key not configured.")
    st.stop()

client = genai.Client(api_key=api_key)

# Study options
subject = st.selectbox(
    "Subject",
    ["Mathematics", "Science", "Social Science", "English", "Hindi"]
)

chapters = {
    "Mathematics": ["Real Numbers", "Polynomials", "Pair of Linear Equations",
                    "Quadratic Equations", "Triangles", "Trigonometry",
                    "Statistics"],
    "Science": ["Chemical Reactions", "Acids Bases and Salts",
                "Metals and Non-metals", "Life Processes",
                "Electricity", "Light"],
    "Social Science": ["Nationalism in Europe", "Resources and Development",
                       "Power Sharing", "Development"],
    "English": ["Reading", "Writing", "Grammar", "Literature"],
    "Hindi": ["व्याकरण", "क्षितिज", "कृतिका"]
}

chapter = st.selectbox("Chapter", chapters[subject])

mode = st.selectbox(
    "Study mode",
    ["Explain a concept", "Solve a question",
     "Practice questions", "Revision notes"]
)

question = st.text_area("What do you want to study?")

if st.button("Generate Answer"):
    if not question.strip():
        st.warning("Enter a question first.")
    else:
        prompt = f"""
You are an expert CBSE Class 10 teacher.

Subject: {subject}
Chapter: {chapter}
Study mode: {mode}

Student's request: {question}

Instructions:
- Explain in simple, accurate language.
- Follow the CBSE Class 10 level.
- Use step-by-step reasoning where needed.
- Include examples.
- Avoid unnecessary advanced concepts.
"""

        with st.spinner("Thinking..."):
            try:
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt
                )
                st.markdown(response.text)

            except Exception as e:
                st.error(f"Something went wrong: {e}")
st.subheader("📚 Upload Sample Papers")

uploaded_files = st.file_uploader(
    "Choose your sample paper PDFs",
    type=["pdf"],
    accept_multiple_files=True
)

if uploaded_files:
    st.success(f"{len(uploaded_files)} PDF(s) uploaded.")
