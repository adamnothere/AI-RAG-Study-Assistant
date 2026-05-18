import os
import re
import uuid
import time
import streamlit as st
import google.generativeai as genai
from dotenv import load_dotenv
from PIL import Image
import json
import string
import nltk
import tempfile
import numpy as np
import re
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer
from gtts import gTTS
from firebase_utils import initialize_firebase
from pdf_utils import process_pdf_for_chatbot
from embedding_utils import chunk_text, embed_chunks, find_similar_chunks
from chat_utils import save_chat_history, load_chat_history, list_all_sessions
from pyrebase_utils import auth_page, logout_user
from config import USER_AVATAR, BOT_AVATAR, GEMINI_MODEL
from sklearn.feature_extraction.text import TfidfVectorizer

#Page Setup
st.set_page_config(page_title="Study with Bobble", page_icon="🫧", layout="wide")
st.markdown('<style>' + open("styles.css").read() + '</style>', unsafe_allow_html=True)
logo_path = "NlpLogo.jpg" 
logo = Image.open(logo_path)

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if "chunked_texts" not in st.session_state:
    st.session_state.chunked_texts = []

#Authentication Setup
if not st.session_state.authenticated:
    auth_page()
    st.stop()

# Environment Setup
os.environ["STREAMLIT_WATCH_FILE_SYSTEM"] = "false"
load_dotenv()

#Firebase & Gemini Initialization
db = initialize_firebase()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel(GEMINI_MODEL)

#Preprocessing Setup
import nltk
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')
try:
    nltk.data.find('corpora/wordnet')
except LookupError:
    nltk.download('wordnet')


with open("slang_mapper.json", "r") as f:
    SLANG_MAP = json.load(f)

ORDINAL_MAP = {
    "1st": "first",
    "2nd": "second",
    "3rd": "third",
    "4th": "fourth",
    "5th": "fifth",
    "6th": "sixth",
    "7th": "seventh",
    "8th": "eighth",
    "9th": "ninth",
    "10th": "tenth"
}

lemmatizer = WordNetLemmatizer()
stop_words = set(stopwords.words("english"))

def normalize_text(text):
    print(f"Original text: {text}")

    # Lowercase and remove punctuations
    text = text.lower().translate(str.maketrans("", "", string.punctuation))
    tokens = word_tokenize(text)

    normalized_tokens = []
    for token in tokens:
        token = SLANG_MAP.get(token, token)  

        if token in stop_words:
            continue

        if token in ORDINAL_MAP:
            normalized_tokens.append(ORDINAL_MAP[token])
        
        
        elif token.isalpha() or token.isdigit() or re.fullmatch(r'\d{1,4}(st|nd|rd|th)?', token):
            normalized_tokens.append(lemmatizer.lemmatize(token))

    print(f"Normalized tokens: {' '.join(normalized_tokens)}")
    return " ".join(normalized_tokens)

# Function to extract keywords using TF-IDF
def extract_keywords(text, num_keywords=5):
    # Tokenize and vectorize the text
    tfidf_vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = tfidf_vectorizer.fit_transform([text])

    feature_names = tfidf_vectorizer.get_feature_names_out()
    scores = tfidf_matrix.toarray().flatten()

    word_score = [(feature_names[i], scores[i]) for i in range(len(feature_names))]

    sorted_word_score = sorted(word_score, key=lambda x: x[1], reverse=True)

    return [word for word, score in sorted_word_score[:num_keywords]]

def highlight_keywords(text, keywords):
    highlighted_text = text
    for keyword in keywords:
        highlighted_text = highlighted_text.replace(
            keyword, f'<span style="color:yellow; font-weight:bold;">{keyword}</span>'
        )
    return highlighted_text

def generate_pop_quiz(text_to_quiz: str, num_questions: int = 5) -> str:
    prompt = (
        f"Create a {num_questions}-question multiple-choice pop quiz based on the following study material:\n\n"
        f"{text_to_quiz}\n\n"
        "Each question should have 4 options labeled A), B), C), and D).\n"
        "After the options, clearly state the correct answer as 'Answer: X' (where X is A, B, C, or D).\n"
        "Please format it like:\n"
        "Q1: Question text?\n"
        "A) Option 1\n"
        "B) Option 2\n"
        "C) Option 3\n"
        "D) Option 4\n"
        "Answer: B\n\n"
        "Then continue with Q2, Q3, etc."
    )
    response = model.generate_content(prompt)
    return response.text.strip()


def display_pop_quiz_interactive(quiz_text: str):
    
    question_blocks = re.findall(r"(Q\d+:.*?)(?=\nQ\d+:|\Z)", quiz_text, flags=re.DOTALL)

    for idx, block in enumerate(question_blocks, 1):  
        if not block.strip():
            continue

        lines = block.strip().split('\n')
        question_line = lines[0] if lines else ''
        options = []
        correct_answer = None

        for line in lines[1:]:
            if line.strip().startswith(('A)', 'B)', 'C)', 'D)')):
                options.append(line.strip())
            elif line.strip().lower().startswith('answer:'):
                correct_answer = line.strip().split(':')[-1].strip().upper()

        if question_line and options:
            with st.expander(f"❓ Question {idx}"):  
                st.markdown(f"**{question_line}**")

                selected = st.radio(f"Select your answer for Question {idx}:", options, key=f"q{idx}")

                if st.button(f"Submit Answer for Q{idx}", key=f"submit{idx}"):
                    user_choice = selected[0]  
                    if user_choice == correct_answer:
                        st.success(f"✅ Correct! You chose {user_choice}.")
                    else:
                        st.error(f"❌ Incorrect. Correct answer is **{correct_answer}**.")

def calculate_word_count(chunks):
    total_words = 0
    for chunk in chunks:
        total_words += len(chunk.split()) 
    return total_words


# Sidebar Mode Selection
with st.sidebar:
    st.image(logo, width=120)
    st.header(f"Welcome, {st.session_state.user.get('name', 'User')}!")
    st.write(f"Email: {st.session_state.user['email']}")
    if st.button("Logout"):
        logout_user()
with st.sidebar:
    st.header("📚 Study Tools")
    with st.expander("✨ Switch Modes", expanded=True):
        mode = st.radio("Choose a mode:", ["💬Chat", "📝Summarize", "🃏Flashcards", "❓Pop Quiz", "🌐Translation"])

#Session State Management
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages, st.session_state.title, st.session_state.created_at, st.session_state.preview = load_chat_history(db, st.session_state.session_id)

# PDF Upload
uploaded_pdfs = st.sidebar.file_uploader("📄 Upload PDFs", type=["pdf"], accept_multiple_files=True)
if uploaded_pdfs:
    st.session_state.extracted_texts = []
    st.session_state.chunked_texts = []
    st.session_state.embeddings = []
    for pdf in uploaded_pdfs:
        cleaned_text = process_pdf_for_chatbot(pdf)
        if cleaned_text.strip():
            print(cleaned_text)
            st.session_state.extracted_texts.append(cleaned_text)
            chunks = chunk_text(cleaned_text)
            embeddings = embed_chunks(chunks)
            st.session_state.chunked_texts.extend(chunks)
            st.session_state.embeddings.append(embeddings)
        else:
            st.warning("No readable text found in this PDF.")

    total_word_count = calculate_word_count(st.session_state.chunked_texts)
    st.sidebar.success(f"Total words in all PDFs: {total_word_count}")
else:
    if "extracted_texts" in st.session_state or "chunked_texts" in st.session_state:
        st.session_state.extracted_texts = []
        st.session_state.chunked_texts = []
        st.session_state.embeddings = []
        st.session_state.pop('pop_quiz', None) 
        st.session_state.pop('num_questions', None)

#Chat Session Sidebar
with st.sidebar:
    st.header("💬 Chat Sessions")
    with st.expander("Manage Sessions", expanded=False):
        if st.button("➕ Start New Chat", use_container_width=True):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.session_state.title = "New Chat"
            save_chat_history(db, st.session_state.session_id, [], st.session_state.title)
            st.rerun()

        all_sessions = list_all_sessions(db)
        if all_sessions:
            session_ids = []
            display_sessions = []
            for sess_id, title, created_at, preview in all_sessions:
                session_ids.append(sess_id)
                session_text = f"{title} ({created_at.split('T')[0]})"
                if preview:
                    session_text += f" - {preview}"
                display_sessions.append(session_text)

            selected_index = session_ids.index(st.session_state.session_id) if st.session_state.session_id in session_ids else 0
            selected_display = st.selectbox("📂 Select a Session", options=display_sessions, index=selected_index)
            selected_session_id = session_ids[display_sessions.index(selected_display)]

            if selected_session_id != st.session_state.session_id:
                st.session_state.session_id = selected_session_id
                st.session_state.messages, st.session_state.title, st.session_state.created_at, st.session_state.preview = load_chat_history(db, selected_session_id)
                st.rerun()

        new_title = st.text_input("✏️ Rename this Chat", value=st.session_state.title)
        if new_title and new_title != st.session_state.title:
            st.session_state.title = new_title
            save_chat_history(db, st.session_state.session_id, st.session_state.messages, st.session_state.title, st.session_state.created_at)

        if st.button("🗑️ Delete This Chat", use_container_width=True):
            user_id = st.session_state.user['uid']
            db.collection("chat_sessions").document(user_id).collection("sessions").document(st.session_state.session_id).delete()
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.session_state.title = "New Chat"
            st.rerun()

    st.divider()
    st.caption(f"🆔 Session ID: {st.session_state.session_id}")

# Modes
if mode == "💬Chat":
    st.title("💬 Chatbot Mode")

    for message in st.session_state.messages:
        avatar = USER_AVATAR if message["role"] == "user" else BOT_AVATAR
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])

    if raw_prompt := st.chat_input("Type your message..."):
        prompt = normalize_text(raw_prompt)
        st.session_state.messages.append({"role": "user", "content": raw_prompt})

        with st.chat_message("user", avatar=USER_AVATAR):
            st.markdown(raw_prompt)

        with st.chat_message("assistant", avatar=BOT_AVATAR):
            message_placeholder = st.empty()

            context_text = "System: You are a helpful assistant.\n\n"
            if st.session_state.chunked_texts:
                all_embeddings = st.session_state.embeddings[0]
                relevant_chunks, most_relevant_chunk, similarity_score = find_similar_chunks(prompt, st.session_state.chunked_texts, all_embeddings)

        
                context_text += "\n\n".join(relevant_chunks) + "\n\n"

                
                with st.expander("🔍 Top Relevant Chunk with Highlighted Keywords"):
                    # Display the similarity score
                    st.write(f"**Similarity Score:** {similarity_score:.4f}")

                    # Highlight the keywords in the most relevant chunk using TF-IDF
                    keywords = extract_keywords(most_relevant_chunk, num_keywords=5)  
                    highlighted_text = highlight_keywords(most_relevant_chunk, keywords) 

                    st.markdown(highlighted_text, unsafe_allow_html=True) 

            for msg in st.session_state.messages:
                role = "User" if msg["role"] == "user" else "Assistant"
                context_text += f"{role}: {msg['content'].strip()}\n\n"
            context_text += f"User: {prompt.strip()}\n\nAssistant:"

            response = model.generate_content(context_text)
            full_response = response.text.strip()

            displayed_text = ""
            for sentence in full_response.split('. '):
                if sentence.strip():
                    displayed_text += sentence + " "
                    message_placeholder.markdown(displayed_text.strip() + "▌")
                    time.sleep(0.4)

            message_placeholder.markdown(displayed_text.strip())

        st.session_state.messages.append({"role": "assistant", "content": full_response})
        save_chat_history(db, st.session_state.session_id, st.session_state.messages, st.session_state.title, st.session_state.created_at)

elif mode == "📝Summarize":
    st.title("📝 Summarization Mode")
    summary_type = st.radio("How would you like to summarize?", ["Simple", "Detailed"], horizontal=True)

    if uploaded_pdfs:
        text_to_summarize = "\n\n".join(st.session_state.extracted_texts)
        if summary_type == "Simple":
            st.success("You chose Simple Summarization!")
            result = model.generate_content(f"Summarize this simply:\n{text_to_summarize}")
            st.markdown(result.text)

        elif summary_type == "Detailed":
            st.success("You chose Detailed Summarization!")
            result = model.generate_content(f"Provide a detailed academic-style summary:\n{text_to_summarize}")
            st.markdown(result.text)
    else:
        st.warning("📄 Please upload at least one PDF to summarize.")

elif mode == "🃏Flashcards":
    st.title("🃏 Flashcards Mode")

    if "chunked_texts" in st.session_state and st.session_state.chunked_texts:
        st.success("Flashcards generated from your uploaded PDFs!")

        # Clean flashcards
        flashcards = [card for card in st.session_state.chunked_texts if card.strip()]

        #Slider to choose number of flashcards
        num_flashcards = st.slider(
            "How many flashcards would you like to study?",
            min_value=1,
            max_value=min(20, len(flashcards)),
            value=min(5, len(flashcards))
        )

        st.divider()

        #Display flashcards
        for idx, card in enumerate(flashcards[:num_flashcards], 1):
            with st.expander(f"Flashcard {idx}"):
                st.markdown(card)

    else:
        st.warning("Please upload some PDFs first to generate flashcards.")

elif mode == "❓Pop Quiz":
    st.title("❓ Pop Quiz Mode")

    if uploaded_pdfs:
        st.success("PDF detected! Ready to generate a pop quiz. 🎯")

        num_questions = st.slider("How many quiz questions do you want?", min_value=3, max_value=15, value=5)

        if st.button("🧠 Generate Pop Quiz"):
            with st.spinner("Generating your pop quiz..."):
                text_to_quiz = "\n\n".join(st.session_state.extracted_texts)
                pop_quiz = generate_pop_quiz(text_to_quiz, num_questions)

                st.session_state.pop_quiz = pop_quiz  
                st.session_state.num_questions = num_questions  

        
        if "pop_quiz" in st.session_state:
            display_pop_quiz_interactive(st.session_state.pop_quiz)


    else:
        st.warning("📄 Please upload at least one PDF to generate a pop quiz.")

elif mode == "🌐Translation":
    st.title("🌐 Word Translation Tool")
    translation_word = st.text_input("Enter a word to translate:")

    language_options = {
        "Malay": "ms",
        "Chinese (Simplified)": "zh-CN",
        "English": "en",
        "German": "de",
        "Tamil": "ta",
        "Japanese": "ja",
        "Korean": "ko",
        "French": "fr",
        "Spanish": "es"
    }
    
    target_language = st.selectbox("Select target language:", list(language_options.keys()))
    language_code = language_options[target_language]  

    if st.button("🔄 Translate"):
        if translation_word: 
            
            translation_prompt = f"Translate the word '{translation_word}' into {target_language}. Only reply with the translated word itself without any explanation."
            translation_response = model.generate_content(translation_prompt)
            translation = translation_response.text.strip()

            
            pronunciation_prompt = f"Give a simple pronunciation guide for the {target_language} word '{translation}'. Only return the pronunciation in plain English syllables."
            pronunciation_response = model.generate_content(pronunciation_prompt)
            pronunciation = pronunciation_response.text.strip()

    
            st.success(f"Translation into {target_language}:")
            st.markdown(f"### 🌟 {translation}")

            st.success("Pronunciation Guide:")
            st.markdown(f"### 🗣️ {pronunciation}")

            
            try:
                tts = gTTS(text=translation, lang=language_code)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                    tts.save(fp.name)
                    st.audio(fp.name, format="audio/mp3")
            except Exception as e:
                st.warning(f"Could not generate audio: {e}")

        else:
            st.warning("Please enter a word first!")



