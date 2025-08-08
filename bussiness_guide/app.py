import streamlit as st

# === Import Use Case UIs ===
# Make sure these files exist in the 'usecases' directory
from usecases.agreement_creator import agreement_creator_ui
from usecases.financial_analyst import financial_analyst_ui
from usecases.compliance_teller import compliance_co_pilot_ui
from usecases.chatbot import company_chatbot_ui
from usecases.stock_advisor import stock_advisor_ui# Assuming you have this file

# === Page Configuration ===
st.set_page_config(
    page_title="BIZVECTA - AI Business Suite",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# === Custom CSS for Professional Look ===
st.markdown("""
<style>
    /* General Styling */
    .stApp {
        background-color: #F0F2F6;
    }
    /* Hide Streamlit Header and Footer */
    #MainMenu, footer {
        visibility: hidden;
    }
    /* Sidebar Styling */
    [data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #e6e6e6;
    }
    [data-testid="stSidebar"] .st-emotion-cache-16txtl3 {
        padding-top: 2rem;
    }
    .sidebar-title {
        font-size: 2.5rem;
        font-weight: bold;
        color: #0A6EBD;
        padding: 0 1rem;
    }
    .sidebar-subtitle {
        font-size: 0.9rem;
        color: #666;
        padding: 0 1rem 1rem 1rem;
        border-bottom: 1px solid #e6e6e6;
    }
    /* Sidebar Navigation Button Styling */
    .nav-button {
        display: flex;
        align-items: center;
        justify-content: flex-start;
        padding: 0.75rem 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        font-size: 1.1rem;
        font-weight: 500;
        color: #333;
        background-color: transparent;
        border: none;
        width: 100%;
        text-align: left;
        transition: background-color 0.2s, color 0.2s;
        cursor: pointer;
    }
    .nav-button:hover {
        background-color: #e8f1fb;
        color: #0A6EBD;
    }
    .nav-button.selected {
        background-color: #0A6EBD;
        color: white;
    }
    .nav-button-icon {
        margin-right: 1rem;
        font-size: 1.5rem;
    }
    /* Card Styling for Homepage */
    .card {
        background-color: white;
        border-radius: 12px;
        padding: 2rem;
        margin-top: 1rem;
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
        transition: all 0.2s ease-in-out;
        text-align: center;
    }
    .card:hover {
        transform: translateY(-5px);
        box-shadow: 0 8px 20px rgba(0,0,0,0.12);
    }
    .card-icon {
        font-size: 3rem;
        margin-bottom: 1rem;
    }
    .card-title {
        font-size: 1.5rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    .card-description {
        font-size: 1rem;
        color: #666;
    }
</style>
""", unsafe_allow_html=True)

# === Sidebar Navigation ===
with st.sidebar:
    st.markdown('<div class="sidebar-title">BIZVECTA</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-subtitle">Your AI-Powered Business Suite</div>', unsafe_allow_html=True)

    # Initialize session state for navigation
    if 'selected_tool' not in st.session_state:
        st.session_state.selected_tool = "🏠 Home"

    tools = {
        "🏠 Home": "home",
        "📄 Agreement Generator": "agreement",
        "📊 Financial Analyzer": "financial",
        "📋 Compliance Co-Pilot": "compliance",
        "🤖 Company Chatbot": "chatbot",
        "📈 Stock & IPO Advisor":"stock_advisor"
    }

    # --- Custom Buttons for Navigation ---
    for tool_name in tools.keys():
        # Create a visible button using markdown and a hidden button for logic
        if st.button(tool_name, key=f"sidebar_{tools[tool_name]}", use_container_width=True):
            st.session_state.selected_tool = tool_name
            st.rerun()

# === Main Page Content ===
if st.session_state.selected_tool == "🏠 Home":
    st.title("Welcome to BIZVECTA 🧠")
    st.subheader("Your All-in-One Platform for Smarter Business Workflows")
    st.markdown("---")

    st.write("Select a tool from the sidebar to get started.")

    col1, col2 = st.columns(2)

    with col1:
        # Card 1: Agreement Generator (Display only)
        st.markdown("""
        <div class="card">
            <div class="card-icon">📄</div>
            <div class="card-title">Agreement Generator</div>
            <div class="card-description">Create professional, ready-to-use legal agreements powered by LLaMA3.</div>
        </div>
        """, unsafe_allow_html=True)

        # Card 3: Compliance Co-Pilot (Display only)
        st.markdown("""
        <div class="card">
            <div class="card-icon">📋</div>
            <div class="card-title">Compliance Co-Pilot</div>
            <div class="card-description">Get an interactive checklist for regulatory requirements using real-time data.</div>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        # Card 2: Financial Analyzer (Display only)
        st.markdown("""
        <div class="card">
            <div class="card-icon">📊</div>
            <div class="card-title">Financial Analyzer</div>
            <div class="card-description">Upload and analyze financial PDFs to get clear, actionable insights and KPIs.</div>
        </div>
        """, unsafe_allow_html=True)

        # Card 4: Company Chatbot (Display only)
        st.markdown("""
        <div class="card">
            <div class="card-icon">🤖</div>
            <div class="card-title">Company Chatbot</div>
            <div class="card-description">A multilingual assistant ready to answer your business questions.</div>
        </div>
        """, unsafe_allow_html=True)


elif st.session_state.selected_tool == "📄 Agreement Generator":
    agreement_creator_ui()

elif st.session_state.selected_tool == "📊 Financial Analyzer":
    financial_analyst_ui()

elif st.session_state.selected_tool == "📋 Compliance Co-Pilot":
    compliance_co_pilot_ui()

elif st.session_state.selected_tool == "🤖 Company Chatbot":
    company_chatbot_ui()

elif st.session_state.selected_tool == "📈 Stock & IPO Advisor":
    stock_advisor_ui()