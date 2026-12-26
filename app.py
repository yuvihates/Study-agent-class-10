
import streamlit as st
from google import genai
from pypdf import PdfReader
import os

st.set_page_config(
    page_title="Class 10 Study Agent",
    page_icon="📚",
    layout="centered"
)

st.title("📚 Class 10 Study Agent")
st.caption("AI-powered CBSE academic assistant")

# Gemini API configuration
api_key = st.secrets.get(
    "GEMINI_API_KEY",
    os.getenv("GEMINI_API_KEY")
)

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
    "Mathematics": [
        "Real Numbers", "Polynomials",
        "Pair of Linear Equations",
        "Quadratic Equations", "Triangles",
        "Trigonometry", "Statistics"
    ],
    "Science": [
        "Chemical Reactions", "Acids Bases and Salts",
        "Metals and Non-metals", "Life Processes",
        "Electricity", "Light"
    ],
    "Social Science": [
        "Nationalism in Europe",
        "Resources and Development",
        "Power Sharing", "Development"
    ],
    "English": ["Reading", "Writing", "Grammar", "Literature"],
    "Hindi": ["व्याकरण", "क्षितिज", "कृतिका"]
}

chapter = st.selectbox("Chapter", chapters[subject])

# PDF reference uploader
st.subheader("📚 Sample Paper References")

uploaded_files = st.file_uploader(
    "Upload sample paper PDFs",
    type=["pdf"],
    accept_multiple_files=True
)

pdf_text = ""

if uploaded_files:
    for pdf in uploaded_files:
        try:
            reader = PdfReader(pdf)

            for page_number, page in enumerate(
                reader.pages, start=1
            ):
                extracted = page.extract_text()

                if extracted:
                    pdf_text += (
                        f"\nSource: {pdf.name}, "
                        f"Page {page_number}\n"
                        f"{extracted}\n"
                    )

        except Exception as e:
            st.warning(f"Could not read {pdf.name}: {e}")

    if pdf_text:
        st.success("PDF text extracted successfully!")
    else:
        st.warning(
            "No readable text found. "
            "The PDFs may be scanned images."
        )

# Study mode
mode = st.selectbox(
    "Study mode",
    [
        "Explain a concept",
        "Solve a question",
        "Practice questions",
        "Revision notes"
    ]
)

question = st.text_area("What do you want to study?")

# Generate answer
if st.button("Generate Answer"):
    if not question.strip():
        st.warning("Enter a question first.")

    else:
        reference_material = (
            pdf_text[:30000]
            if pdf_text
            else "No PDFs uploaded."
        )

        prompt = f"""
You are an expert CBSE Class 10 teacher.

Subject: {subject}
Chapter: {chapter}
Study mode: {mode}

UPLOADED SAMPLE PAPER REFERENCES:
{reference_material}

Student's request:
{question}

Instructions:
- Explain in simple, accurate language.
- Follow the CBSE Class 10 syllabus.
- Use uploaded PDFs as reference when relevant.
- If using a question from a PDF, mention its filename
  and page number.
- Never invent PDF references.
- If the PDFs contain no relevant information,
  use your subject knowledge.
- Show mathematical expressions clearly.
- Use step-by-step reasoning where needed.
- Include examples when useful.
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
