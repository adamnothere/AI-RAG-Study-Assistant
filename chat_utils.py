import streamlit as st
from firebase_admin import firestore

def save_chat_history(db, session_id, messages, title="Untitled Session", created_at=None):
    user_id = st.session_state.user['uid']  
    session_ref = db.collection("chat_sessions").document(user_id).collection("sessions").document(session_id)

    session_ref.set({
        "messages": messages,
        "title": title,
        "created_at": created_at if created_at else firestore.SERVER_TIMESTAMP 
    })

def load_chat_history(db, session_id):
    user_id = st.session_state.user['uid']
    session_ref = db.collection("chat_sessions").document(user_id).collection("sessions").document(session_id)
    session = session_ref.get()

    if session.exists:
        data = session.to_dict()
        return data.get("messages", []), data.get("title", "Untitled"), str(data.get("created_at", "")), data.get("preview", "")
    else:
        return [], "Untitled", "", ""

def list_all_sessions(db):
    user_id = st.session_state.user['uid']
    sessions_ref = db.collection("chat_sessions").document(user_id).collection("sessions")

    all_sessions = []
    for doc in sessions_ref.stream():
        session = doc.to_dict()
        all_sessions.append((doc.id, session.get("title", "Untitled"), str(session.get("created_at", "")), session.get("preview", "")))

    return all_sessions

