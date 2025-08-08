import streamlit as st
import requests
from bs4 import BeautifulSoup
import re

from llama_index.core import VectorStoreIndex, Document, Settings
from llama_index.llms.groq import Groq
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.query_engine import RetrieverQueryEngine

# === API Keys & Initializations ===
GROQ_API_KEY = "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"
SERPER_API_KEY = "3d9988df76b485d1778ed1f69dbcd8e14df90fc2"


# === LlamaIndex & Model Configuration ===
@st.cache_resource
def get_llm():
    return Groq(api_key=GROQ_API_KEY, model="llama3-8b-8192")


@st.cache_resource
def get_embed_model():
    return HuggingFaceEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")


Settings.llm = get_llm()
Settings.embed_model = get_embed_model()


# === Core Logic Functions (Unchanged) ===
@st.cache_resource(show_spinner="Connecting to legal databases...")
def initialize_compliance_index():
    sources = {
        "FSSAI": "https://foscos.fssai.gov.in/", "GST": "https://www.gst.gov.in/",
        "MCA": "https://www.mca.gov.in/", "Startup India": "https://www.startupindia.gov.in/",
        "Labour Ministry": "https://labour.gov.in/", "India Code": "https://www.indiacode.nic.in/",
        "PRS India": "https://prsindia.org/","clear tax":"https://cleartax.in/",
    }
    docs = []
    for name, url in sources.items():
        try:
            res = requests.get(url, timeout=10)
            soup = BeautifulSoup(res.text, "html.parser")
            text = "\n".join([t.get_text() for t in soup.find_all(["p", "li", "div"])]).strip()
            if text:
                doc = Document(text=text[:20000], metadata={"source": name, "url": url})
                docs.append(doc)
        except Exception as e:
            print(f"⚠️ Could not scrape {url}: {e}")

    if not docs:
        st.error("Fatal Error: Could not scrape any data sources. Please check network connection.")
        return None
    return VectorStoreIndex.from_documents(docs)


def fetch_sector_news(sector):
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    data = {"q": f"latest {sector} sector business compliance laws regulations India"}
    try:
        res = requests.post("https://google.serper.dev/news", json=data, headers=headers)
        res.raise_for_status()
        results = res.json().get("news", [])
        return [f"- [{item['title']}]({item['link']})" for item in results[:5]]
    except Exception as e:
        return [f"⚠️ Error fetching news: {e}"]


def generate_compliance_advice(user_profile, news_links, query_engine):
    retrieval_query = (
        f"Generate a detailed compliance and HR law overview for a new "
        f"{user_profile['size']} {user_profile['business_type']} business in the {user_profile['sector']} sector, "
        f"located in {user_profile['location']}, India. Include licenses, acts, and typical costs."
    )
    try:
        retrieved_context = query_engine.query(retrieval_query)
    except Exception as e:
        st.error(f"Error during context retrieval: {e}")
        return ""

    profile_desc = (
        f"Business Type: {user_profile['business_type']}, Size: {user_profile['size']}, "
        f"Sector: {user_profile['sector']}, Ownership: {user_profile['ownership']}, Location: {user_profile['location']}"
    )
    generation_prompt = f"""
        You are an expert Indian compliance advisor. Your task is to synthesize the provided context and news into a structured guide for the user.
        **USER BUSINESS PROFILE:**
        {profile_desc}
        **RETRIEVED CONTEXT FROM LEGAL DATABASES:**
        {retrieved_context}
        **RECENT NEWS UPDATES:**
        {news_links}
        **YOUR TASK:**
        Based *only* on the information above, create a detailed compliance guide. Your response MUST include the following sections.
        1.  **Mandatory Licenses**: For each license, you MUST provide a direct, clickable markdown link to the official government portal.
            **MANDATORY FORMAT EXAMPLE**: - **GST Registration**: Obtain from the [Official GST Portal](https://www.gst.gov.in/).
        2.  **Applicable Acts**: Key Central and State acts mentioned in the context.
        3.  **HR & Labour Compliances**: A summary of key central-level HR laws.
        4.  **Penalties for Non-Compliance**: Major risks and fines.
        Finally, you MUST create a checklist for the founder .
        **CRITICAL INSTRUCTION**: You MUST enclose this entire checklist between the unique tags START_CHECKLIST and END_CHECKLIST.
        **EXAMPLE OF CORRECT CHECKLIST FORMAT**:
        START_CHECKLIST
        - Register the business entity.
        - Apply for PAN/TAN.
        - Obtain GST registration.
        END_CHECKLIST
    """
    try:
        final_advice = Settings.llm.complete(generation_prompt)
        return str(final_advice)
    except Exception as e:
        st.error(f"Error during final advice generation: {e}")
        return ""


def parse_advice(advice_text):
    start_tag = "START_CHECKLIST"
    end_tag = "END_CHECKLIST"

    if re.search(start_tag, advice_text, re.IGNORECASE) and re.search(end_tag, advice_text, re.IGNORECASE):
        parts = re.split(f"{start_tag}|{end_tag}", advice_text, flags=re.IGNORECASE)
        pre_checklist_part = parts[0]
        checklist_section = parts[1]
        post_checklist_part = parts[2]
        main_advice = pre_checklist_part.strip() + post_checklist_part.strip()
        checklist_lines = [line.strip("-•✅* ").strip() for line in checklist_section.strip().split('\n') if
                           line.strip()]
        return main_advice, checklist_lines
    else:
        return advice_text, []


# --- NEW & IMPROVED UI FUNCTIONS ---

# --- FIXED: More compact and "cute" timeline table ---
def display_timeline(checklist_items):
    """Renders a compact timeline table with checkboxes."""
    st.header("Step-by-Step Compliance Timeline")
    st.write("Your interactive checklist to get your business compliant.")

    with st.container(border=True):
        # Create table headers
        col1, col2 = st.columns([0.15, 0.85])
        with col1:
            st.markdown("**✅ Status**")
        with col2:
            st.markdown("**Compliance Task**")
        st.divider()

        # Create table rows
        for i, item in enumerate(checklist_items):
            col1, col2 = st.columns([0.15, 0.85])
            with col1:
                st.checkbox(label=item, key=f"task_{i}", label_visibility="collapsed")
            with col2:
                # Add a little top padding to align text with checkbox
                st.markdown(f"<div style='padding-top: 5px;'>{item}</div>", unsafe_allow_html=True)


# --- FIXED: HR cards now use st.container to prevent rendering bugs ---
def display_creative_law_cards():
    """Displays key HR laws in a creative, informative card format."""
    st.subheader("Key Compliance Areas at a Glance")

    hr_laws_data = [
        # ... (data is the same as before) ...
        {
            "icon": "🤰", "title": "Maternity Benefit Act", "color": "#FF6B6B",
            "details": """<ul><li><strong>Benefit:</strong> 26 weeks paid leave for the first two children.</li><li><strong>Applicability:</strong> All establishments with 10+ employees.</li><li><strong>Crèche Facility:</strong> Mandatory for establishments with 50+ employees.</li></ul>"""
        },
        {
            "icon": "💰", "title": "Minimum Wages Act", "color": "#4ECDC4",
            "details": """<ul><li><strong>Purpose:</strong> Sets the minimum wage rates for various scheduled employments.</li><li><strong>Authority:</strong> Both Central & State governments fix/revise rates.</li><li><strong>Variation:</strong> Wages differ based on state, skill level, and occupation zone.</li></ul>"""
        },
        {
            "icon": "🏦", "title": "EPF Act (Provident Fund)", "color": "#45B7D1",
            "details": """<ul><li><strong>Applicability:</strong> Establishments with 20+ employees.</li><li><strong>Contribution:</strong> 12% by employee, matched by employer.</li><li><strong>Salary Ceiling:</strong> Mandatory for employees with basic salary up to ₹15,000/month.</li></ul>"""
        },
        {
            "icon": "🏥", "title": "ESI Act (Employee State Insurance)", "color": "#F9A825",
            "details": """<ul><li><strong>Purpose:</strong> Provides medical, sickness, and disablement benefits.</li><li><strong>Applicability:</strong> Non-seasonal factories and establishments with 10+ employees.</li><li><strong>Salary Ceiling:</strong> Mandatory for employees earning up to ₹21,000/month.</li></ul>"""
        },
        {
            "icon": "⚖️", "title": "POSH Act", "color": "#9B59B6",
            "details": """<ul><li><strong>Purpose:</strong> Prevents sexual harassment of women at the workplace.</li><li><strong>ICC Mandate:</strong> Internal Complaints Committee required for firms with 10+ employees.</li><li><strong>Requirement:</strong> Regular awareness training for all employees is mandatory.</li></ul>"""
        },
        {
            "icon": "⏰", "title": "Shops & Establishment Act", "color": "#34495E",
            "details": """<ul><li><strong>Governed by:</strong> State-specific legislation (varies by location).</li><li><strong>Regulates:</strong> Working hours, rest intervals, overtime, and weekly holidays.</li><li><strong>Covers:</strong> Shops, commercial establishments, hotels, etc.</li></ul>"""
        }
    ]

    num_columns = 3
    for i in range(0, len(hr_laws_data), num_columns):
        row_laws = hr_laws_data[i:i + num_columns]
        cols = st.columns(num_columns)
        for j, law in enumerate(row_laws):
            with cols[j]:
                # Using st.container(border=True) is more robust
                with st.container(border=True):
                    st.markdown(
                        f"""
                        <div style="padding: 10px; border-top: 5px solid {law['color']};">
                            <div style="display: flex; align-items: center; margin-bottom: 10px;">
                                <span style="font-size: 2.5em; margin-right: 15px;">{law['icon']}</span>
                                <h5 style="margin: 0;">{law['title']}</h5>
                            </div>
                            {law['details']}
                        </div>
                        """,
                        unsafe_allow_html=True
                    )


def display_hr_chatbot(query_engine):
    """Creates an interactive chatbot interface for HR questions."""
    st.subheader("Ask Your Specific HR Question")

    if "hr_messages" not in st.session_state:
        st.session_state.hr_messages = [
            {"role": "assistant", "content": "Hi! How can I help you with Indian HR laws today?"}]

    for message in st.session_state.hr_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("e.g., What are the rules for PF contribution?"):
        st.session_state.hr_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Searching HR legal texts..."):
                response = query_engine.query(f"Answer this Indian HR law question concisely: {prompt}")
                st.markdown(str(response))

        st.session_state.hr_messages.append({"role": "assistant", "content": str(response)})


# --- MAIN UI FUNCTION ---
def compliance_co_pilot_ui():
    st.set_page_config(page_title="India Compliance Co-Pilot", page_icon="✈️", layout="wide")

    if "results" not in st.session_state:
        st.session_state.results = None

    st.title("✈️ India Compliance Co-Pilot")
    st.caption("Your AI-powered guide for Indian business compliance and HR laws.")

    with st.expander("🚀 Start Here: Tell Us About Your Business", expanded=st.session_state.results is None):
        with st.form("compliance_form"):
            col1, col2, col3 = st.columns(3)
            with col1:
                business_type = st.selectbox("🏢 Business Type", ["Service", "Manufacturing", "Trade"])
                size = st.selectbox("📈 Business Size", ["Micro (Startup)", "Small", "Medium"])
            with col2:
                sector = st.selectbox("💡 Sector", ["IT / SaaS", "E-commerce & Retail", "Food & Beverage", "Pharma",
                                                   "Finance (Fintech)", "Manufacturing"])
                ownership = st.selectbox("⚖️ Ownership Structure",
                                         ["Private Limited", "LLP", "Proprietorship", "Partnership","public"])
            with col3:
                location = st.selectbox("📍 Location (State)",
                                        ["Karnataka", "Maharashtra", "Delhi", "Tamil Nadu", "Telangana"])

            submitted = st.form_submit_button("Generate My Compliance Guide", use_container_width=True)

    index = initialize_compliance_index()
    if index is None: return

    query_engine = RetrieverQueryEngine(index.as_retriever(similarity_top_k=3))

    if submitted:
        with st.spinner("Step 1: Retrieving context... Step 2: Generating your guide..."):
            user_profile = {"business_type": business_type, "size": size, "sector": sector, "ownership": ownership,
                            "location": location}
            news_section = "\n".join(fetch_sector_news(sector))
            advice = generate_compliance_advice(user_profile, news_section, query_engine)
            main_advice, checklist_lines = parse_advice(advice)

            st.session_state.results = {
                "main_advice": main_advice,
                "checklist_lines": checklist_lines,
                "news_section": news_section,
                "sector": sector,
            }
            if "hr_messages" in st.session_state:
                del st.session_state.hr_messages

            st.success("Your personalized compliance report is ready!")
            st.rerun()

    if st.session_state.results:
        results = st.session_state.results
        tab1, tab2, tab3, tab4 = st.tabs(
            ["📝 **Compliance Report**", "🧭 **Founder's Timeline**", "📰 **Sector News**", "⚖️ **HR Helpdesk**"])

        with tab1:
            st.header("Personalized Compliance Report")
            st.markdown(results["main_advice"], unsafe_allow_html=True)

        with tab2:
            if results["checklist_lines"]:
                display_timeline(results["checklist_lines"])
            else:
                st.warning("The AI did not provide a structured timeline.")

        with tab3:
            st.header(f"Latest Legal News for the {results['sector']} Sector")
            st.markdown(results["news_section"], unsafe_allow_html=True)

        with tab4:
            st.header("HR Law & Compliance Helpdesk")
            display_creative_law_cards()
            st.divider()
            display_hr_chatbot(query_engine)


if __name__ == "__main__":
    compliance_co_pilot_ui()