import streamlit as st
import fitz
import re
import google.generativeai as genai

# --------------------------------------------------
# Page Config
# --------------------------------------------------
st.set_page_config(page_title="AI Personalized Learning", layout="centered")
st.title("AI-Based Personalized Learning System")

# --------------------------------------------------
# LLM Setup
# --------------------------------------------------
genai.configure(api_key="AIzaSyCttWInB9zCRaF_Bmla83gBSS0VIUNYvR4")
model = genai.GenerativeModel("models/gemini-flash-latest")

def call_llm(prompt):
    response = model.generate_content(prompt)
    try:
        return response.candidates[0].content.parts[0].text
    except Exception:
        return "Could not generate response."

# --------------------------------------------------
# Session State
# --------------------------------------------------
if "notes_text" not in st.session_state:
    st.session_state.notes_text = None
    st.session_state.score = 0
    st.session_state.attempts = 0

    st.session_state.difficulty = 1
    st.session_state.correct_streak = 0
    st.session_state.wrong_streak = 0
    st.session_state.level3_correct = 0

    st.session_state.current_topic = "General"
    st.session_state.current_question = None
    st.session_state.correct_answer = None
    st.session_state.explanation = None
    st.session_state.answered = False

# --------------------------------------------------
# Status
# --------------------------------------------------
st.subheader("Progress")
st.write(f"Score: {st.session_state.score}")
st.write(f"Attempts: {st.session_state.attempts}")
st.write(f"Difficulty Level: {st.session_state.difficulty}")
st.write(f"Current Topic: {st.session_state.current_topic}")
st.divider()

# --------------------------------------------------
# PDF Helpers
# --------------------------------------------------
def extract_text_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text

def clean_text(text):
    text = re.sub(r'\n+', '\n', text)
    text = re.sub(r'Page\s+\d+', '', text, flags=re.IGNORECASE)
    return text.strip()

def extract_topics(text):
    lines = text.split("\n")
    topics = [line.strip() for line in lines if len(line.split()) < 6]
    return list(dict.fromkeys(topics))[:5]  # first few headings

# --------------------------------------------------
# PDF Upload
# --------------------------------------------------
st.subheader("Upload Study Notes")

uploaded_pdf = st.file_uploader("Upload PDF notes", type=["pdf"])

if uploaded_pdf and st.session_state.notes_text is None:
    with open("temp.pdf", "wb") as f:
        f.write(uploaded_pdf.read())

    raw = extract_text_from_pdf("temp.pdf")
    cleaned = clean_text(raw)

    if len(cleaned) < 300:
        st.error("PDF text too small or unreadable.")
    else:
        st.session_state.notes_text = cleaned
        st.session_state.topics = extract_topics(cleaned)
        st.session_state.current_topic = st.session_state.topics[0]
        st.success("PDF processed successfully.")

# --------------------------------------------------
# Question Generator
# --------------------------------------------------
def generate_question():
    difficulty_map = {
        1: "factual (definition-based)",
        2: "conceptual (why/how based)",
        3: "application-based (scenario)"
    }

    prompt = f"""
You are a tutor.

Generate ONE MCQ from the topic:
{st.session_state.current_topic}

Difficulty: {difficulty_map[st.session_state.difficulty]}

Rules:
- 4 options (A-D)
- End with:
Correct Answer: <OPTION LETTER>

Notes:
{st.session_state.notes_text[:3000]}
"""
    output = call_llm(prompt)

    match = re.search(r"Correct Answer:\s*([A-D])", output)
    correct = match.group(1) if match else None
    question_text = re.sub(r"Correct Answer:\s*[A-D]", "", output).strip()

    return question_text, correct

# --------------------------------------------------
# Explanation Generator
# --------------------------------------------------
def explain_why_wrong(user_choice):
    prompt = f"""
A student answered incorrectly.

Student chose: {user_choice}
Correct answer: {st.session_state.correct_answer}

Explain why the student's answer is wrong using ONLY the notes.

Notes:
{st.session_state.notes_text[:3000]}
"""
    return call_llm(prompt)

# --------------------------------------------------
# Learning Loop
# --------------------------------------------------
if st.session_state.notes_text:

    if st.button("Generate Question"):
        q, ans = generate_question()
        st.session_state.current_question = q
        st.session_state.correct_answer = ans
        st.session_state.explanation = None
        st.session_state.answered = False

    if st.session_state.current_question:
        st.subheader("Question")
        st.markdown(st.session_state.current_question)

        if not st.session_state.answered:
            col1, col2, col3, col4 = st.columns(4)
            user_choice = None

            if col1.button("A"): user_choice = "A"
            if col2.button("B"): user_choice = "B"
            if col3.button("C"): user_choice = "C"
            if col4.button("D"): user_choice = "D"

            if user_choice:
                st.session_state.attempts += 1
                st.session_state.answered = True

                if user_choice == st.session_state.correct_answer:
                    st.success("Correct!")
                    st.session_state.score += 1
                    st.session_state.correct_streak += 1
                    st.session_state.wrong_streak = 0

                    if st.session_state.difficulty == 3:
                        st.session_state.level3_correct += 1

                    if st.session_state.correct_streak >= 2:
                        st.session_state.difficulty = min(3, st.session_state.difficulty + 1)
                        st.session_state.correct_streak = 0

                else:
                    st.error("Incorrect.")
                    st.session_state.wrong_streak += 1
                    st.session_state.correct_streak = 0
                    st.session_state.explanation = explain_why_wrong(user_choice)

                    if st.session_state.wrong_streak >= 2:
                        st.session_state.difficulty = max(1, st.session_state.difficulty - 1)
                        st.session_state.wrong_streak = 0

        else:
            if st.session_state.explanation:
                st.info("Why this answer is wrong:")
                st.write(st.session_state.explanation)

            # Topic mastery check
            if st.session_state.level3_correct >= 3:
                st.success("Topic mastered! Moving to next topic.")
                st.session_state.level3_correct = 0
                st.session_state.difficulty = 1

                idx = st.session_state.topics.index(st.session_state.current_topic)
                if idx + 1 < len(st.session_state.topics):
                    st.session_state.current_topic = st.session_state.topics[idx + 1]
                else:
                    st.session_state.current_topic = "Revision"

            st.info("Click 'Generate Question' to continue.")
