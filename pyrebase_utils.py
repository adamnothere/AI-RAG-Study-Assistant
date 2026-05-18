import firebase_admin
import streamlit as st
import pyrebase
import time
from firebase_admin import credentials, firestore, auth

def initialize_pyrebase():
    config = {
        "apiKey": "AIzaSyBksOTsWgiw_m4jHdsO8tbyyyKQt5RJV74",
        "authDomain": "chatbot-cf669.firebaseapp.com",
        "databaseURL": "https://chatbot-cf669.firebaseio.com",
        "projectId": "chatbot-cf669",
        "storageBucket": "chatbot-cf669.appspot.com",   
        "messagingSenderId": "223518765917",
        "appId": "1:223518765917:web:68ec3791a3853584feeeb4",
        "measurementId": "G-ZHXR2T81R6"
    }
    return pyrebase.initialize_app(config)

def initialize_firebase():
    try:
        if not firebase_admin._apps:   
            cred = credentials.Certificate("firebase_credentials.json")
            firebase_admin.initialize_app(cred)
        return firestore.client()
    except Exception as e:
        st.error(f"Firebase initialization failed: {str(e)}")
        st.stop()

def login_user(email, password):
    try:
        firebase = initialize_pyrebase()
        auth_instance = firebase.auth()
        user = auth_instance.sign_in_with_email_and_password(email, password)

        db = initialize_firebase()
        user_doc = db.collection("users").document(user['localId']).get()
        user_data = user_doc.to_dict() if user_doc.exists else {}

        st.success("✅ Login successful!")
        st.session_state.user = {
            'uid': user['localId'],
            'email': user['email'],
            'idToken': user['idToken'],
            'name': user_data.get('name', 'User')
        }
        st.session_state.authenticated = True
        return True

    except Exception as e:
        error_msg = str(e)

        if "INVALID_EMAIL" in error_msg:
            st.error("🚫 Invalid email address format. Please check your email.")
        elif "EMAIL_NOT_FOUND" in error_msg:
            st.error("🚫 Email not registered. Please register first.")
        elif "INVALID_PASSWORD" in error_msg:
            st.error("🚫 Incorrect password. Please try again.")
        elif "USER_DISABLED" in error_msg:
            st.error("🚫 This user account has been disabled by an administrator.")
        else:
            st.error(f"Login failed: {error_msg}")

        return False

def register_user(email, password, name):
    try:
        if len(password) < 6:
            st.error("Password must be at least 6 characters")
            return False

        firebase = initialize_pyrebase()
        auth_instance = firebase.auth()
        user = auth_instance.create_user_with_email_and_password(email, password)

        db = initialize_firebase()
        db.collection("users").document(user['localId']).set({
            "email": email,
            "name": name,
            "created_at": firestore.SERVER_TIMESTAMP
        })

        return True

    except Exception as e:
        error_msg = str(e)
        
        if "EMAIL_EXISTS" in error_msg:
            st.error("🚫 This email is already registered. Please log in instead.")
        else:
            st.error(f"Registration failed: {error_msg}")
        return False
    
def logout_user():
    st.session_state.authenticated = False
    st.session_state.pop('user', None)
    st.session_state.pop('messages', None)
    st.session_state.pop('pdf_text', None)
    st.rerun()

def auth_page():
    st.title("🫧Chat with Bobble🫧")

    # Initialize session state for form control
    if 'current_form' not in st.session_state:
        st.session_state.current_form = 'login'

    # Container for form display
    form_container = st.empty()

    # Display the appropriate form based on state
    if st.session_state.current_form == 'login':
        with form_container.container():
            display_login_form()
    else:
        with form_container.container():
            display_register_form()

def display_login_form():
    with st.form("login_form"):
        st.subheader("Login")
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        login_submit = st.form_submit_button("Login")
        
        if login_submit:
            if login_user(email, password):
                st.rerun()

    st.markdown("---")
    if st.button("Need an account? Register here"):
        st.session_state.current_form = 'register'
        st.rerun()

def display_register_form():
    with st.form("register_form"):
        st.subheader("Register")
        name = st.text_input("Full Name", key="register_name")
        email = st.text_input("Email", key="register_email")
        password = st.text_input("Password", type="password", key="register_password")
        confirm_password = st.text_input("Confirm Password", type="password", key="confirm_password") 
        register_submit = st.form_submit_button("Register")
        
        if register_submit:
            if password != confirm_password:
                st.error("Passwords don't match!")
            elif len(password) < 6:
                st.error("Password must be at least 6 characters")
            else:
                with st.spinner("Creating account..."):
                    if register_user(email, password, name):
                        success_placeholder = st.empty()
                        success_placeholder.success("✅ Registration successful! Redirecting to login...")
                        time.sleep(3)
                        st.session_state.current_form = 'login'
                        st.session_state.register_success = True
                        st.rerun()

    st.markdown("---")
    if st.button("Already have an account? Login here"):
        st.session_state.current_form = 'login'
        st.rerun()

    # Show success message if redirected from successful registration
    if st.session_state.get('register_success'):
        st.success("✅ Registration successful! Please login with your new account.")
        del st.session_state.register_success