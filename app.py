import streamlit as st
from google import genai
from pypdf import PdfReader
from datetime import datetime, date, timedelta
import json
import os
import time
import uuid
from pathlib import Path

# ============================================================
# APARA VIDYA | Single-file Streamlit academic workspace
# ============================================================

st.set_page_config(
    page_title="APARA VIDYA",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = Path(".")
DATA_FILE = APP_DIR / "apara_vidya_data.json"
MODEL_NAME = "gemini-3.5-flash-lite"

# These are starter chapter maps, not a claim that this is the
# final official CBSE 2026-27 syllabus. Edit/add chapters in-app.
SYLLABUS = {
    "Mathematics": [
        "Real Numbers", "Polynomials", "Pair of Linear Equations in Two Variables",
        "Quadratic Equations", "Arithmetic Progressions", "Triangles",
        "Coordinate Geometry", "Introduction to Trigonometry",
        "Some Applications of Trigonometry", "Circles", "Areas Related to Circles",
        "Surface Areas and Volumes", "Statistics", "Probability",
    ],
    "Science": [
        "Chemical Reactions and Equations", "Acids, Bases and Salts",
        "Metals and Non-metals", "Carbon and its Compounds",
        "Life Processes", "Control and Coordination", "How do Organisms Reproduce?",
        "Heredity", "Light: Reflection and Refraction", "The Human Eye and the Colourful World",
        "Electricity", "Magnetic Effects of Electric Current",
        "Our Environment",
    ],
    "Social Science": [
        "The Rise of Nationalism in Europe", "Nationalism in India",
        "The Making of a Global World", "The Age of Industrialisation",
        "Print Culture and the Modern World", "Resources and Development",
        "Forest and Wildlife Resources", "Water Resources", "Agriculture",
        "Minerals and Energy Resources", "Manufacturing Industries",
        "Lifelines of National Economy", "Power Sharing", "Federalism",
        "Gender, Religion and Caste", "Political Parties", "Outcomes of Democracy",
        "Development", "Sectors of the Indian Economy", "Money and Credit",
        "Globalisation and the Indian Economy", "Consumer Rights",
    ],
    "English": [
        "Reading Skills", "Writing Skills", "Grammar",
        "A Letter to God", "Nelson Mandela: Long Walk to Freedom",
        "Two Stories about Flying", "From the Diary of Anne Frank",
        "Glimpses of India", "Mijbil the Otter", "Madam Rides the Bus",
        "The Sermon at Benares", "The Proposal",
        "Dust of Snow", "Fire and Ice", "A Tiger in the Zoo",
        "How to Tell Wild Animals", "The Ball Poem", "Amanda!",
        "The Trees", "Fog", "The Tale of Custard the Dragon", "For Anne Gregory",
        "A Triumph of Surgery", "The Thief's Story", "The Midnight Visitor",
        "A Question of Trust", "Footprints Without Feet", "The Making of a Scientist",
        "The Necklace", "Bholi", "The Book That Saved the Earth",
    ],
    "Hindi": [
        "अपठित बोध", "व्याकरण", "लेखन",
        "बड़े भाई साहब", "डायरी का एक पन्ना", "तताँरा-वामीरो कथा",
        "तीसरी कसम के शिल्पकार शैलेन्द्र", "अब कहाँ दूसरों के दुख से दुखी होने वाले",
        "पतझर में टूटी पत्तियाँ", "कारतूस",
        "साखी", "पद", "मनुष्यता", "पर्वत प्रदेश में पावस",
        "तोप", "कर चले हम फ़िदा", "आत्मत्राण",
        "हरिहर काका", "सपनों के-से दिन", "टोपी शुक्ला",
    ],
}

SUBJECTS = list(SYLLABUS.keys())
STATUSES = ["Not started", "Learning", "Completed", "Needs revision"]
MODES = ["Explain a concept", "Solve a question", "Practice questions", "Revision notes", "Evaluate my answer", "Make a study plan"]

# ----------------------------- Persistence -----------------------------

def default_data():
    progress = {}
    for subject, chapters in SYLLABUS.items():
        progress[subject] = {
            chapter: {"status": "Not started", "notes": ""}
            for chapter in chapters
        }
    return {
        "progress": progress,
        "sessions": [],
        "tests": [],
        "mistakes": [],
        "pdf_library": [],
        "settings": {"theme": "Night", "daily_target": 3.0},
    }

def load_data():
    if DATA_FILE.exists():
        try:
            with DATA_FILE.open("r", encoding="utf-8") as f:
                saved = json.load(f)
            base = default_data()
            base.update(saved)
            for subject, chapters in SYLLABUS.items():
                base.setdefault("progress", {}).setdefault(subject, {})
                for chapter in chapters:
                    base["progress"][subject].setdefault(
                        chapter, {"status": "Not started", "notes": ""}
                    )
            return base
        except Exception:
            st.warning("The local data file could not be read. A fresh workspace was loaded.")
    return default_data()

def save_data():
    try:
        with DATA_FILE.open("w", encoding="utf-8") as f:
            json.dump(DATA, f, ensure_ascii=False, indent=2)
        return True
    except Exception as exc:
        st.error(f"Could not save local data: {exc}")
        return False

DATA = load_data()

if "chat" not in st.session_state:
    st.session_state.chat = []
if "timer" not in st.session_state:
    st.session_state.timer = {
        "running": False, "paused": False, "subject": "Mathematics",
        "chapter": "", "started_at": None, "last_resumed_at": None,
        "active_seconds": 0, "break_started_at": None, "break_seconds": 0,
        "breaks": [], "label": "Study session",
    }
if "pdf_context" not in st.session_state:
    st.session_state.pdf_context = ""
if "pdf_names" not in st.session_state:
    st.session_state.pdf_names = []

# ----------------------------- AI setup -----------------------------

def get_client():
    key = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", ""))
    if not key:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception:
        return None

def ask_gemini(prompt, system_instruction=None):
    client = get_client()
    if client is None:
        raise RuntimeError(
            "Gemini API key not found. Add GEMINI_API_KEY in Streamlit Secrets."
        )
    full_prompt = prompt
    if system_instruction:
        full_prompt = system_instruction + "\n\n" + prompt
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=full_prompt,
    )
    if not getattr(response, "text", None):
        raise RuntimeError("Gemini returned an empty response. Try again.")
    return response.text

ALIA_SYSTEM = """
You are Alia, a precise and patient CBSE Class 10 academic tutor.
Teach conceptually, use clear steps, and distinguish facts from assumptions.
For mathematics and science, show working and explain why each step is valid.
Stay within the student's selected subject and chapter when possible.
Do not invent textbook quotations, syllabus rules, or marking criteria.
If a question depends on a specific board syllabus detail, say when verification is needed.
Use readable Markdown and LaTeX for equations.
"""

def fmt_seconds(seconds):
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def timer_elapsed():
    t = st.session_state.timer
    active = t["active_seconds"]
    if t["running"] and not t["paused"] and t["last_resumed_at"]:
        active += int(time.time() - t["last_resumed_at"])
    return active

def total_study_seconds():
    return sum(int(s.get("active_seconds", 0)) for s in DATA["sessions"])

def today_study_seconds():
    today = date.today().isoformat()
    return sum(
        int(s.get("active_seconds", 0))
        for s in DATA["sessions"]
        if s.get("date") == today
    )

# ----------------------------- Theme / CSS -----------------------------

theme = DATA["settings"].get("theme", "Night")

if theme == "Desert":
    bg = "#D8C4A0"       # Dune sand
    panel = "#C6AE88"
    accent = "#702D3B"   # Burgundy
    accent2 = "#C46B35"  # Burnt orange
    fg = "#17191D"       # Charcoal text
    muted = "#51483F"
    sidebar_bg = "#C6AE88"
else:
    bg = "#17191D"       # Charcoal
    panel = "#263F61"    # Space blue
    accent = "#526B4D"   # Doomsday green
    accent2 = "#C46B35"  # Burnt orange
    fg = "#F2F0E9"
    muted = "#B7B9B5"
    sidebar_bg = "#11151D"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');

:root {{
    color-scheme: {'light' if theme == 'Desert' else 'dark'};
}}

.stApp {{
    background: {bg};
    color: {fg};
    font-family: 'Manrope', sans-serif;
}}

[data-testid="stSidebar"] {{
    background: {sidebar_bg};
    border-right: 1px solid {accent}66;
}}

[data-testid="stHeader"] {{
    background: transparent;
}}

h1, h2, h3, h4 {{
    color: {fg};
    letter-spacing: -0.035em;
}}

p, label, [data-testid="stMarkdownContainer"] {{
    color: {fg};
}}

small, .muted, [data-testid="stCaptionContainer"] {{
    color: {muted};
}}

.hero, .agent, .metric {{
    background: {panel};
    border: 1px solid {accent}66;
    border-radius: 16px;
    color: {fg};
    padding: 18px;
}}

.hero {{
    background: linear-gradient(120deg, {panel}, {accent}22);
}}

.agent {{
    background: linear-gradient(145deg, {panel}, {accent}20);
    min-height: 170px;
}}

.eyebrow {{
    color: {accent};
    font-family: 'DM Mono', monospace;
    letter-spacing: 3px;
    font-size: .72rem;
}}

.metric-label {{
    color: {muted};
    font-size: .78rem;
    text-transform: uppercase;
    letter-spacing: .08em;
}}

.metric-value {{
    color: {fg};
    font-size: 1.8rem;
    font-weight: 800;
}}

.tag {{
    display: inline-block;
    border: 1px solid {accent}88;
    color: {accent};
    border-radius: 30px;
    padding: .18rem .55rem;
    font-size: .7rem;
    font-family: 'DM Mono', monospace;
}}

.stButton > button {{
    background: {accent};
    color: #FFFFFF;
    border: 1px solid {accent};
    border-radius: 10px;
    font-weight: 700;
}}

.stButton > button:hover {{
    background: {accent2};
    color: #FFFFFF;
    border-color: {accent2};
}}

.stButton > button:focus {{
    border-color: {accent2};
    box-shadow: 0 0 0 2px {accent2}55;
}}

.stTextInput input,
.stTextArea textarea,
[data-baseweb="select"] > div {{
    background: {panel};
    color: {fg};
    border-color: {accent}88;
}}

[data-testid="stMetric"] {{
    background: {panel};
    border: 1px solid {accent}55;
    border-radius: 12px;
}}

[data-testid="stProgressBar"] > div > div {{
    background: {accent};
}}

[data-testid="stExpander"] {{
    border: 1px solid {accent}55;
    border-radius: 12px;
}}

hr {{
    border-color: {accent}66;
}}

footer {{
    visibility: hidden;
}}
</style>
""", unsafe_allow_html=True)

# ----------------------------- Sidebar navigation -----------------------------

with st.sidebar:
    st.markdown("<div class='eyebrow'>ACADEMIC INTELLIGENCE SYSTEM</div>", unsafe_allow_html=True)
    st.markdown("# 📚 APARA VIDYA")
    st.caption("Class X · Knowledge, measured.")
    page_options = ["Dashboard", "Alia · AI Tutor", "Loki · Timekeeper", "Test Centre", "Progress", "Library", "Settings"]
    requested_page = st.session_state.pop("force_page", "Dashboard")
    page_index = page_options.index(requested_page) if requested_page in page_options else 0
    page = st.radio(
        "WORKSPACE",
        page_options,
        index=page_index,
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("**TODAY**")
    st.metric("Study time", fmt_seconds(today_study_seconds()))
    st.caption(f"Daily target: {DATA['settings'].get('daily_target', 3.0):g} hours")
    st.progress(min(1.0, today_study_seconds() / max(1, DATA["settings"].get("daily_target", 3.0) * 3600)))
    st.divider()
    st.caption("Alia: academic intelligence")
    st.caption("Loki: time and session tracking")

# ----------------------------- Dashboard -----------------------------

if page == "Dashboard":
    st.markdown("<div class='eyebrow'>YOUR ACADEMIC COMMAND CENTRE</div>", unsafe_allow_html=True)
    st.markdown("<div class='hero'><h1>पार्थ, यू नीड टू लॉक इन.</h1><p>Build understanding. Track the work. Identify what needs attention.</p></div>", unsafe_allow_html=True)
    st.write("")
    total_hours = total_study_seconds() / 3600
    sessions_count = len(DATA["sessions"])
    completed = sum(
        1 for subj in DATA["progress"].values()
        for item in subj.values() if item.get("status") == "Completed"
    )
    total_chapters = sum(len(x) for x in DATA["progress"].values())
    tests_count = len(DATA["tests"])
    c1, c2, c3, c4 = st.columns(4)
    for col, label, value in [
        (c1, "TOTAL STUDY", f"{total_hours:.1f} h"),
        (c2, "SESSIONS", str(sessions_count)),
        (c3, "CHAPTERS COMPLETED", f"{completed}/{total_chapters}"),
        (c4, "TESTS ATTEMPTED", str(tests_count)),
    ]:
        with col:
            st.markdown(f"<div class='metric'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div></div>", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([1.25, 1])
    with left:
        st.subheader("Continue studying")
        subject = st.selectbox("Subject", SUBJECTS, key="dash_subject")
        chapter_options = list(DATA["progress"].get(subject, {}).keys())
        if not chapter_options:
            chapter_options = SYLLABUS[subject]
        chapter = st.selectbox("Chapter", chapter_options, key="dash_chapter")
        status = DATA["progress"].get(subject, {}).get(chapter, {}).get("status", "Not started")
        st.caption(f"Current status: **{status}**")
        if st.button("Open Alia with this chapter", type="primary", use_container_width=True):
            st.session_state.quick_subject = subject
            st.session_state.quick_chapter = chapter
            st.session_state.chat = []
            st.session_state.force_page = "Alia · AI Tutor"
            st.rerun()
        if st.button("Start a Loki session", use_container_width=True):
            t = st.session_state.timer
            if not t["running"]:
                t.update({
                    "running": True, "paused": False, "subject": subject,
                    "chapter": chapter, "started_at": time.time(),
                    "last_resumed_at": time.time(), "active_seconds": 0,
                    "break_started_at": None, "break_seconds": 0, "breaks": [],
                    "label": "Study session",
                })
                st.toast("Loki session started.")
                st.rerun()
            else:
                st.warning("A Loki session is already active.")
    with right:
        st.subheader("Agents")
        st.markdown("""
        <div class='agent'>
          <div class='tag'>ACADEMIC ASSISTANT</div>
          <div class='agent-name'>ALIA</div>
          <p>Concept explanations, worked solutions, practice, revision, tests and PDF-grounded help.</p>
        </div>
        <br>
        <div class='agent'>
          <div class='tag'>TIMEKEEPER</div>
          <div class='agent-name'>LOKI</div>
          <p>Study sessions, breaks, subject-level time records and daily study totals.</p>
        </div>
        """, unsafe_allow_html=True)
    st.subheader("Recent sessions")
    if DATA["sessions"]:
        for s in reversed(DATA["sessions"][-5:]):
            st.write(f"**{s.get('subject','—')} · {s.get('chapter','—')}**  |  {s.get('date','')}  |  {fmt_seconds(s.get('active_seconds',0))} active")
    else:
        st.info("No sessions recorded yet. Loki is currently unemployed.")

# ----------------------------- Alia tutor -----------------------------

elif page == "Alia · AI Tutor":
    st.markdown("<div class='eyebrow'>ALIA / ACADEMIC INTELLIGENCE</div>", unsafe_allow_html=True)
    st.title("Alia")
    st.caption("Ask questions, work through problems, practise, revise and evaluate.")
    c1, c2, c3 = st.columns(3)
    with c1:
        default_subject = st.session_state.pop("quick_subject", "Mathematics")
        subject = st.selectbox("Subject", SUBJECTS, index=SUBJECTS.index(default_subject) if default_subject in SUBJECTS else 0)
    with c2:
        chapter_list = list(DATA["progress"].get(subject, {}).keys()) or SYLLABUS[subject]
        default_chapter = st.session_state.pop("quick_chapter", chapter_list[0])
        chapter = st.selectbox("Chapter", chapter_list, index=chapter_list.index(default_chapter) if default_chapter in chapter_list else 0)
    with c3:
        mode = st.selectbox("Study mode", MODES)
    question = st.text_area("What are we working on?", placeholder="Paste a question, name a concept, or describe what you don't understand.", height=110)
    use_pdf = st.checkbox("Use my processed PDF references as context", value=bool(st.session_state.pdf_context))
    if st.button("Ask Alia", type="primary", use_container_width=True):
        if not question.strip():
            st.warning("Enter a question or topic first.")
        else:
            prompt = f"""
Subject: {subject}
Chapter: {chapter}
Mode: {mode}
Student request: {question}

PDF reference context (if available):
{st.session_state.pdf_context[:24000] if use_pdf else "Not requested."}

Respond as a Class 10 tutor. Structure the answer clearly. For a solution, show each step.
For practice mode, give questions first and keep answers in a separate answer key.
For evaluation mode, assess the student's response against the question and explain missing points.
"""
            with st.spinner("Alia is working through it..."):
                try:
                    answer = ask_gemini(prompt, ALIA_SYSTEM)
                    st.session_state.chat.append({"role": "user", "text": question, "subject": subject, "chapter": chapter, "mode": mode})
                    st.session_state.chat.append({"role": "assistant", "text": answer})
                    st.session_state.last_answer = answer
                except Exception as exc:
                    st.error(str(exc))
    if st.session_state.chat:
        st.divider()
        st.subheader("Conversation")
        for msg in st.session_state.chat:
            with st.chat_message(msg["role"]):
                st.markdown(msg["text"])
        if st.button("Clear conversation"):
            st.session_state.chat = []
            st.rerun()
    if st.session_state.get("last_answer"):
        with st.expander("Save a point to your mistake notebook"):
            mistake = st.text_area("What should you revisit?", key="mistake_text")
            if st.button("Save revision point"):
                if mistake.strip():
                    DATA["mistakes"].append({
                        "id": str(uuid.uuid4()), "date": date.today().isoformat(),
                        "subject": subject, "chapter": chapter, "text": mistake.strip()
                    })
                    save_data()
                    st.success("Added to your revision notebook.")

# ----------------------------- Loki timer -----------------------------

elif page == "Loki · Timekeeper":
    st.markdown("<div class='eyebrow'>LOKI / TIMEKEEPER</div>", unsafe_allow_html=True)
    st.title("Loki")
    st.caption("Track active study time separately from breaks.")
    t = st.session_state.timer
    if not t["running"]:
        st.subheader("Start a session")
        s1, s2 = st.columns(2)
        with s1:
            subject = st.selectbox("Subject", SUBJECTS, key="loki_subject")
        with s2:
            chapters = list(DATA["progress"].get(subject, {}).keys()) or SYLLABUS[subject]
            chapter = st.selectbox("Chapter", chapters, key="loki_chapter")
        label = st.text_input("Session label", value="Study session")
        if st.button("Start session", type="primary", use_container_width=True):
            t.update({
                "running": True, "paused": False, "subject": subject,
                "chapter": chapter, "started_at": time.time(),
                "last_resumed_at": time.time(), "active_seconds": 0,
                "break_started_at": None, "break_seconds": 0, "breaks": [],
                "label": label or "Study session",
            })
            st.rerun()
    else:
        active = timer_elapsed()
        elapsed_break = t["break_seconds"]
        if t["break_started_at"]:
            elapsed_break += int(time.time() - t["break_started_at"])
        a, b, c = st.columns(3)
        a.metric("ACTIVE STUDY", fmt_seconds(active))
        b.metric("BREAK TIME", fmt_seconds(elapsed_break))
        c.metric("STATUS", "On break" if t["break_started_at"] else ("Paused" if t["paused"] else "Studying"))
        st.markdown(f"### {t['subject']} · {t['chapter']}")
        st.caption(f"{t.get('label','Study session')} · Started {datetime.fromtimestamp(t['started_at']).strftime('%H:%M')}")
        st.info("Use Refresh timer to update the displayed clock. The elapsed time is calculated from timestamps, not from button presses.")
        if not t["paused"] and not t["break_started_at"]:
            if st.button("Pause", use_container_width=True):
                t["active_seconds"] = active
                t["paused"] = True
                t["last_resumed_at"] = None
                st.rerun()
        elif t["paused"]:
            if st.button("Resume", type="primary", use_container_width=True):
                t["paused"] = False
                t["last_resumed_at"] = time.time()
                st.rerun()
        if not t["paused"] and not t["break_started_at"]:
            if st.button("Start break", use_container_width=True):
                t["active_seconds"] = active
                t["last_resumed_at"] = None
                t["break_started_at"] = time.time()
                st.rerun()
        if t["break_started_at"]:
            if st.button("End break / resume study", type="primary", use_container_width=True):
                duration = int(time.time() - t["break_started_at"])
                t["break_seconds"] += duration
                t["breaks"].append({"duration": duration, "ended_at": datetime.now().isoformat(timespec="seconds")})
                t["break_started_at"] = None
                t["last_resumed_at"] = time.time()
                st.rerun()
        x, y = st.columns(2)
        with x:
            if st.button("Refresh timer", use_container_width=True):
                st.rerun()
        with y:
            if st.button("End and save session", type="primary", use_container_width=True):
                if t["break_started_at"]:
                    t["break_seconds"] += int(time.time() - t["break_started_at"])
                    t["breaks"].append({"duration": int(time.time() - t["break_started_at"]), "ended_at": datetime.now().isoformat(timespec="seconds")})
                elif not t["paused"] and t["last_resumed_at"]:
                    t["active_seconds"] += int(time.time() - t["last_resumed_at"])
                record = {
                    "id": str(uuid.uuid4()), "date": date.today().isoformat(),
                    "started_at": datetime.fromtimestamp(t["started_at"]).isoformat(timespec="seconds"),
                    "ended_at": datetime.now().isoformat(timespec="seconds"),
                    "subject": t["subject"], "chapter": t["chapter"],
                    "label": t["label"], "active_seconds": int(t["active_seconds"]),
                    "break_seconds": int(t["break_seconds"]), "breaks": t["breaks"],
                }
                DATA["sessions"].append(record)
                save_data()
                st.session_state.timer = {
                    "running": False, "paused": False, "subject": "Mathematics",
                    "chapter": "", "started_at": None, "last_resumed_at": None,
                    "active_seconds": 0, "break_started_at": None, "break_seconds": 0,
                    "breaks": [], "label": "Study session",
                }
                st.success("Session saved.")
                st.rerun()
    st.divider()
    st.subheader("Session history")
    if DATA["sessions"]:
        for s in reversed(DATA["sessions"][-20:]):
            st.write(f"**{s['date']} · {s['subject']} / {s['chapter']}**")
            st.caption(f"{s.get('label','Study')} · {fmt_seconds(s['active_seconds'])} active · {fmt_seconds(s.get('break_seconds',0))} break")
    else:
        st.caption("No saved sessions yet.")

# ----------------------------- Test Centre -----------------------------

elif page == "Test Centre":
    st.markdown("<div class='eyebrow'>ASSESSMENT / TEST CENTRE</div>", unsafe_allow_html=True)
    st.title("Test Centre")
    st.caption("Generate a practice paper, attempt it, then have Alia evaluate your answers.")
    c1, c2, c3 = st.columns(3)
    with c1:
        subject = st.selectbox("Subject", SUBJECTS, key="test_subject")
    with c2:
        chapters = list(DATA["progress"].get(subject, {}).keys()) or SYLLABUS[subject]
        chapter = st.selectbox("Chapter", chapters, key="test_chapter")
    with c3:
        marks = st.selectbox("Maximum marks", [10, 20, 30, 40, 50, 80], index=2)
    duration = st.selectbox("Duration", [15, 20, 30, 45, 60, 90, 120], index=2)
    difficulty = st.selectbox("Difficulty", ["Mixed CBSE level", "Foundational", "Standard", "Challenging"])
    include_answers = st.checkbox("Generate a separate answer key", value=True)
    if st.button("Generate practice paper", type="primary", use_container_width=True):
        prompt = f"""
Create an original Class 10 CBSE-style practice paper.
Subject: {subject}
Chapter: {chapter}
Maximum marks: {marks}
Suggested duration: {duration} minutes
Difficulty: {difficulty}
Include a sensible mix of objective, short-answer, reasoning/competency and longer questions where appropriate to the subject.
Ensure the marks add up exactly to {marks}. Do not claim this is an official CBSE paper.
{"Put the answer key and marking points after a clear divider." if include_answers else "Do not include answers."}
Use clean numbered formatting.
"""
        with st.spinner("Alia is drafting the paper..."):
            try:
                st.session_state.generated_test = ask_gemini(prompt, ALIA_SYSTEM)
                st.session_state.generated_test_meta = {"subject": subject, "chapter": chapter, "marks": marks, "duration": duration}
            except Exception as exc:
                st.error(str(exc))
    if st.session_state.get("generated_test"):
        st.divider()
        st.markdown(st.session_state.generated_test)
        meta = st.session_state.get("generated_test_meta", {})
        st.download_button(
            "Download paper as text",
            data=st.session_state.generated_test,
            file_name=f"{meta.get('subject','practice')}_{meta.get('chapter','paper').replace(' ','_')}.txt",
            mime="text/plain",
        )
        st.subheader("Submit your attempt")
        attempt = st.text_area("Write or paste your answers. Label them by question number.", height=220)
        if st.button("Evaluate my attempt", type="primary"):
            eval_prompt = f"""
Evaluate this student's attempt using the generated paper.
Paper:
{st.session_state.generated_test}

Student attempt:
{attempt}

Give: marks per question where possible, total score out of {meta.get('marks','the stated maximum')},
what was correct, missing points, corrections, and 3 specific revision priorities.
Be fair. If handwriting/working is absent or an answer cannot be judged, say so rather than inventing marks.
"""
            with st.spinner("Alia is checking the attempt..."):
                try:
                    evaluation = ask_gemini(eval_prompt, ALIA_SYSTEM)
                    st.session_state.test_evaluation = evaluation
                    DATA["tests"].append({
                        "date": date.today().isoformat(), "subject": meta.get("subject"),
                        "chapter": meta.get("chapter"), "max_marks": meta.get("marks"),
                        "evaluation": evaluation,
                    })
                    save_data()
                except Exception as exc:
                    st.error(str(exc))
    if st.session_state.get("test_evaluation"):
        st.subheader("Evaluation")
        st.markdown(st.session_state.test_evaluation)

# ----------------------------- Progress -----------------------------

elif page == "Progress":
    st.markdown("<div class='eyebrow'>MEASUREMENT / PROGRESS</div>", unsafe_allow_html=True)
    st.title("Progress")
    st.caption("Mark chapters honestly. The dashboard only becomes useful when the inputs are real.")
    subject = st.selectbox("Choose subject", SUBJECTS, key="progress_subject")
    chapters = list(DATA["progress"].get(subject, {}).keys())
    if not chapters:
        chapters = SYLLABUS[subject]
        DATA["progress"][subject] = {c: {"status": "Not started", "notes": ""} for c in chapters}
    for chapter in chapters:
        item = DATA["progress"][subject][chapter]
        with st.expander(f"{chapter} · {item.get('status','Not started')}"):
            new_status = st.selectbox(
                "Status", STATUSES,
                index=STATUSES.index(item.get("status", "Not started")),
                key=f"status_{subject}_{chapter}",
            )
            new_notes = st.text_area("Notes / topics to revisit", value=item.get("notes", ""), key=f"notes_{subject}_{chapter}", height=70)
            if st.button("Save chapter", key=f"save_{subject}_{chapter}"):
                item["status"] = new_status
                item["notes"] = new_notes
                save_data()
                st.toast("Chapter progress saved.")
    st.divider()
    st.subheader("Subject overview")
    for subj in SUBJECTS:
        items = DATA["progress"].get(subj, {})
        total = len(items)
        done = sum(1 for v in items.values() if v.get("status") == "Completed")
        st.write(f"**{subj}** · {done}/{total} completed")
        st.progress(done / max(1, total))
    st.subheader("Mistake notebook")
    if DATA["mistakes"]:
        for m in reversed(DATA["mistakes"]):
            st.write(f"**{m['subject']} · {m['chapter']}**")
            st.caption(f"{m['date']} · {m['text']}")
    else:
        st.caption("No revision points saved.")

# ----------------------------- Library -----------------------------

elif page == "Library":
    st.markdown("<div class='eyebrow'>REFERENCE / LIBRARY</div>", unsafe_allow_html=True)
    st.title("PDF Library")
    st.caption("Upload text-based PDFs. Scanned/image-only PDFs may need OCR and won't extract reliably here.")
    uploads = st.file_uploader("Add PDF references", type=["pdf"], accept_multiple_files=True)
    if uploads and st.button("Process PDF references", type="primary"):
        extracted_parts = []
        saved_names = []
        for uploaded in uploads:
            try:
                reader = PdfReader(uploaded)
                pages = []
                for page_no, pdf_page in enumerate(reader.pages):
                    text = pdf_page.extract_text() or ""
                    if text.strip():
                        pages.append(f"[{uploaded.name} · page {page_no + 1}]\n{text}")
                extracted_parts.append("\n\n".join(pages))
                saved_names.append(uploaded.name)
                if not any(x.get("name") == uploaded.name for x in DATA["pdf_library"]):
                    DATA["pdf_library"].append({
                        "name": uploaded.name, "pages": len(reader.pages),
                        "processed_on": datetime.now().isoformat(timespec="seconds"),
                    })
            except Exception as exc:
                st.error(f"{uploaded.name}: {exc}")
        st.session_state.pdf_context = "\n\n".join(extracted_parts)[:100000]
        st.session_state.pdf_names = saved_names
        save_data()
        st.success(f"Processed {len(saved_names)} PDF(s). Extracted text is available to Alia in this session.")
    st.subheader("Your references")
    if DATA["pdf_library"]:
        for item in DATA["pdf_library"]:
            st.write(f"**{item['name']}** · {item.get('pages','?')} pages")
            st.caption(f"Processed: {item.get('processed_on','')}")
    else:
        st.info("No PDF references recorded.")
    if st.session_state.pdf_context:
        st.success(f"PDF text currently loaded for Alia: {', '.join(st.session_state.pdf_names)}")
        st.caption(f"Available extracted text: {len(st.session_state.pdf_context):,} characters (capped at 100,000).")
        if st.button("Clear loaded PDF text"):
            st.session_state.pdf_context = ""
            st.session_state.pdf_names = []
            st.rerun()
    st.warning("This single-file version stores PDF names and metadata locally. Extracted PDF text is session memory only and must be reprocessed after a new session.")

# ----------------------------- Settings -----------------------------

elif page == "Settings":
    st.markdown("<div class='eyebrow'>CONFIGURATION / PREFERENCES</div>", unsafe_allow_html=True)
    st.title("Settings")
    st.subheader("Appearance")
    chosen_theme = st.radio("Theme", ["Night", "Desert"], index=0 if DATA["settings"].get("theme", "Night") == "Night" else 1, horizontal=True)
    target = st.number_input("Daily study target (hours)", min_value=0.5, max_value=16.0, value=float(DATA["settings"].get("daily_target", 3.0)), step=0.5)
    if st.button("Save settings", type="primary"):
        DATA["settings"]["theme"] = chosen_theme
        DATA["settings"]["daily_target"] = target
        save_data()
        st.success("Settings saved. Theme changes fully after rerun.")
        st.rerun()
    st.divider()
    st.subheader("Data")
    st.caption(f"Local data file: {DATA_FILE.resolve()}")
    st.download_button(
        "Export all app data (JSON)",
        data=json.dumps(DATA, ensure_ascii=False, indent=2),
        file_name="apara_vidya_backup.json",
        mime="application/json",
    )
    restore = st.file_uploader("Restore from an APARA VIDYA JSON backup", type=["json"], key="restore_json")
    if restore and st.button("Restore backup"):
        try:
            restored = json.load(restore)
            if not isinstance(restored, dict) or "progress" not in restored:
                raise ValueError("This does not look like an APARA VIDYA backup.")
            with DATA_FILE.open("w", encoding="utf-8") as f:
                json.dump(restored, f, ensure_ascii=False, indent=2)
            st.success("Backup restored. Reload the app.")
        except Exception as exc:
            st.error(f"Restore failed: {exc}")
    st.warning("Local JSON storage is convenient, not a production database. Streamlit Cloud may reset local files after a restart or redeployment. Export backups regularly.")

# ----------------------------- Footer -----------------------------

st.divider()
st.caption("APARA VIDYA · CLASS X · Academic Intelligence System")
# ============================================================
# APARA VIDYA | DAILY REFLECTION
# ============================================================

st.divider()
st.header("📓 Daily Reflection")

today = date.today().isoformat()

if "daily_notes" not in st.session_state:
    st.session_state.daily_notes = ""

st.caption(f"Progress journal | {today}")

daily_notes = st.text_area(
    "What did you accomplish today?",
    value=st.session_state.daily_notes,
    placeholder="Topics studied, concepts understood, mistakes, pending work...",
    height=150,
    key="daily_reflection"
)

if st.button("Save Daily Reflection"):
    DATA.setdefault("daily_logs", {})
    DATA["daily_logs"][today] = daily_notes
    save_data(DATA)
    st.success("Daily reflection saved.")

st.subheader("Previous Reflections")

logs = DATA.get("daily_logs", {})

for log_date, notes in sorted(logs.items(), reverse=True):
    with st.expander(log_date):
        st.write(notes)
