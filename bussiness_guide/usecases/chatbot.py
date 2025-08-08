import os
import re
import streamlit as st
import requests
import asyncio
from bs4 import BeautifulSoup
from langdetect import detect
from langchain.text_splitter import CharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

# === Groq Config (Keep your original key) ===
GROQ_API_KEY = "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"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_NAME = "llama3-8b-8192"

PAGES = [
    "https://trivectadigital.com/",
    "https://trivectadigital.com/about-us/",
    "https://trivectadigital.com/services/",
    "https://trivectadigital.com/contact-us/"
]

# === Bot Persona ===
BOT_NAME = "BIZVECTA"
BOT_AVATAR = "🤖"  # You can use an emoji or a URL to an image
USER_AVATAR = "👤"

# === Asyncio Loop Fix ===
try:
    asyncio.get_running_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())


# --- Core Logic Functions (Unchanged) ---

@st.cache_data
def scrape_trivecta():
    content = ""
    for url in PAGES:
        try:
            res = requests.get(url)
            soup = BeautifulSoup(res.text, 'html.parser')
            for tag in soup.find_all(['p', 'h1', 'h2', 'h3', 'li']):
                text = tag.get_text(strip=True)
                if text:
                    content += text + "\n"
        except Exception as e:
            st.warning(f"❌ Failed to fetch {url}: {e}")
    return content.strip()


def split_text(text):
    splitter = CharacterTextSplitter(separator=". ", chunk_size=500, chunk_overlap=50)
    return splitter.split_text(text)


@st.cache_resource
def create_or_load_vectorstore(text_chunks, path="vector_store"):
    embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

    if os.path.exists(path):
        try:
            return FAISS.load_local(path, embedding_model, allow_dangerous_deserialization=True)
        except Exception as e:
            st.warning(f"⚠️ Error loading vectorstore: {e}. Creating a new one.")

    vectorstore = FAISS.from_texts(text_chunks, embedding_model)
    vectorstore.save_local(path)
    return vectorstore


def detect_language(text):
    try:
        return detect(text)
    except:
        return "en"


def call_groq_llama3(prompt):
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.4,
        "max_tokens": 512
    }

    response = requests.post(GROQ_API_URL, headers=headers, json=data)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def generate_answer(query, context):
    lang = detect_language(query)
    prompt = (
        f"You are a helpful and friendly assistant for the company Trivecta Digital. Your name is {BOT_NAME}.\n"
        f"Strictly use only the following context to answer the user's question. Do not make up information.\n"
        f"Context:\n{context}\n\n"
        f"Question (in {lang}): {query}\n\n"
        f"Your response must be in the same language as the question ({lang})."
    )
    return call_groq_llama3(prompt)


@st.cache_resource
def setup_vectorstore():
    with st.spinner("🧠 Teaching the bot about Trivecta Digital... Please wait."):
        content = scrape_trivecta()
        chunks = split_text(content)
        return create_or_load_vectorstore(chunks)


# --- UI Enhancement Functions ---

def inject_custom_css():
    st.markdown("""
        <style>
            /* Main app background */
            .stApp {
                background-color: #f0f2f6;
            }

            /* Chat bubbles */
            [data-testid="stChatMessage"] {
                border-radius: 20px;
                padding: 1rem 1.25rem;
                margin-bottom: 1rem;
                box-shadow: 0 4px 6px rgba(0,0,0,0.05);
                border: 1px solid transparent;
                transition: all 0.3s ease;
            }

            /* Assistant's message */
            [data-testid="stChatMessage"]:has(span[data-testid="chatAvatarIcon-assistant"]) {
                background-color: #ffffff;
                border-color: #e0e0e0;
            }

            /* User's message */
            [data-testid="stChatMessage"]:has(span[data-testid="chatAvatarIcon-user"]) {
                background-color: #d0eaff; /* Light blue */
            }

            /* Chat input box */
            [data-testid="stChatInput"] {
                background-color: #ffffff;
                border-radius: 12px;
                box-shadow: 0 -2px 10px rgba(0,0,0,0.05);
            }
            [data-testid="stTextInput"] input {
                border-radius: 8px;
                border: 1px solid #ccc;
            }
            [data-testid="stButton"] button {
                 border-radius: 8px;
            }
        </style>
    """, unsafe_allow_html=True)


# --- The NEW Creative UI ---

def company_chatbot_ui():
    st.set_page_config(page_title=f"{BOT_NAME} for Trivecta", page_icon=BOT_AVATAR, layout="centered")
    inject_custom_css()

    st.title(f"{BOT_AVATAR} {BOT_NAME} Assistant")
    st.caption("Your friendly AI guide to Trivecta Digital")

    vectorstore = setup_vectorstore()

    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hi there! How can I help you learn about Trivecta Digital today?"}]

    # Display chat messages from history
    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar=BOT_AVATAR if message["role"] == "assistant" else USER_AVATAR):
            st.markdown(message["content"])

    # Accept user input
    if query := st.chat_input("Ask about services, contact info, etc."):
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": query})
        # Display user message
        with st.chat_message("user", avatar=USER_AVATAR):
            st.markdown(query)

        # Generate and display assistant response
        with st.chat_message("assistant", avatar=BOT_AVATAR):
            with st.spinner("🔍 Thinking..."):
                docs = vectorstore.similarity_search(query, k=4)
                context = "\n".join([doc.page_content for doc in docs])

                answer = generate_answer(query, context)
                st.markdown(answer)

                # Add a source expander
                with st.expander("✨ See the source of this information"):
                    st.info(context.replace("\n", "\n\n"))

        # Add assistant response to chat history
        st.session_state.messages.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    company_chatbot_ui()