import streamlit as st
import requests
import fitz  # PyMuPDF
from llama_index.core import VectorStoreIndex, Document, Settings
from llama_index.llms.groq import Groq
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
import io
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import black
import re
from datetime import datetime

# === API Keys & Model Configuration ===
GROQ_API_KEY = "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"
SERPER_API_KEY = "3d9988df76b485d1778ed1f69dbcd8e14df90fc2"


# --- LlamaIndex & Model Configuration ---
@st.cache_resource
def get_llm():
    return Groq(api_key=GROQ_API_KEY, model="llama3-70b-8192")


@st.cache_resource
def get_embed_model():
    return HuggingFaceEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")


Settings.llm = get_llm()
Settings.embed_model = get_embed_model()


# --- Core Logic Functions ---

def fetch_serper_data(query):
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    payload = {"q": query}
    try:
        response = requests.post("https://google.serper.dev/search", json=payload, headers=headers)
        response.raise_for_status()
        return response.json().get("organic", [])
    except Exception as e:
        print(f"⚠️ Serper API error for query '{query}': {e}")
        return []


# --- NEW: Economic Calendar Function ---
@st.cache_data(ttl=3600, show_spinner="Fetching upcoming economic events...")
def fetch_economic_calendar_events():
    """Fetches and parses economic calendar events using Serper."""
    query = "economic calendar India upcoming events RBI policy inflation IIP data"
    results = fetch_serper_data(query)
    if not results:
        return "Not available", []

    events = []
    # Keywords to identify high-impact events
    high_impact_keywords = ['rbi', 'policy', 'repo', 'inflation', 'cpi', 'gdp', 'iip', 'fiscal deficit']
    # Simple parsing of titles and snippets
    for item in results[:8]:
        title = item.get('title', '').lower()
        snippet = item.get('snippet', '').lower()
        text_to_search = title + " " + snippet

        # Naive date extraction (looks for month names, etc.) - can be improved
        date_match = re.search(
            r'(\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b)|(upcoming|next week)', text_to_search)
        date = date_match.group(0) if date_match else "Upcoming"

        # Determine impact
        impact = "High" if any(keyword in text_to_search for keyword in high_impact_keywords) else "Medium"

        event = {
            "title": item.get('title'),
            "date": date.title(),
            "impact": impact,
            "link": item.get('link')
        }
        events.append(event)

    # Create a formatted string for the LLM prompt
    llm_context = "--- UPCOMING ECONOMIC EVENTS ---\n"
    for event in events:
        llm_context += f"- Date: {event['date']}, Event: {event['title']}, Impact: {event['impact']}\n"

    return llm_context, events


@st.cache_data(ttl=3600, show_spinner="Fetching real-time market data...")
def get_comprehensive_market_data():
    ipo_query = "latest and upcoming IPOs in India stock market news moneycontrol"
    nifty_stocks_query = "top Nifty 50 stocks to invest in moneycontrol analysis"
    investment_ideas_query = "best stocks to buy now in India for long term moneycontrol"
    market_trends_query = "current Indian stock market trends and sector analysis economic times"

    ipo_results = fetch_serper_data(ipo_query)
    nifty_stocks_results = fetch_serper_data(nifty_stocks_query)
    investment_ideas_results = fetch_serper_data(investment_ideas_query)
    market_trends_results = fetch_serper_data(market_trends_query)

    def format_results(title, results):
        if not results: return f"--- {title} ---\nNot available.\n"
        formatted_list = [f"- [{item.get('title', '')}]({item.get('link')}): {item.get('snippet', '')}" for item in
                          results[:5]]
        return f"--- {title} ---\n" + "\n".join(formatted_list) + "\n"

    full_data = format_results("LATEST IPO NEWS (Source: Moneycontrol)", ipo_results)
    full_data += format_results("TOP NIFTY 50 STOCKS ANALYSIS (Source: Moneycontrol)", nifty_stocks_results)
    full_data += format_results("GENERAL INVESTMENT IDEAS (Source: Moneycontrol)", investment_ideas_results)
    full_data += format_results("CURRENT MARKET TRENDS (Source: Economic Times)", market_trends_results)
    return full_data


def extract_text_from_uploads(uploaded_files):
    full_text = ""
    if not uploaded_files: return ""
    for uploaded_file in uploaded_files:
        try:
            file_bytes = uploaded_file.getvalue()
            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                full_text += "\n".join(page.get_text() for page in doc)
                full_text += "\n--- End of Document ---\n"
        except Exception as e:
            st.error(f"Error reading {uploaded_file.name}: {e}")
    return full_text


# --- NEW: Goal-Based Planning Helper Function ---
def calculate_required_sip(target_amount, years, annual_rate=12):
    """Calculates the required monthly SIP to reach a target corpus."""
    if years <= 0 or target_amount <= 0:
        return 0
    # Formula for Future Value of a SIP: FV = P * [((1 + i)^n - 1) / i] * (1 + i)
    # We solve for P (monthly SIP)
    r = (annual_rate / 100) / 12  # Monthly rate of return
    n = years * 12  # Number of months (installments)
    # P = FV / [((1 + r)^n - 1) / r] * (1 + r)
    if r == 0: return target_amount / n
    sip_amount = target_amount / (((pow(1 + r, n) - 1) / r) * (1 + r))
    return round(sip_amount)


def create_report_pdf(report_text):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=(8.5 * inch, 11 * inch),
                            topMargin=0.75 * inch, bottomMargin=0.75 * inch)

    styles = getSampleStyleSheet()
    styles['h3'].fontSize = 14
    styles['h3'].spaceAfter = 6
    bullet_style = styles['Bullet']
    bullet_style.firstLineIndent = 0
    bullet_style.leftIndent = 18
    bullet_style.spaceBefore = 2
    code_style = styles['Code']
    code_style.fontName = 'Courier'
    code_style.fontSize = 9
    code_style.leading = 11
    code_style.leftIndent = 12
    code_style.rightIndent = 12

    story = []
    lines = report_text.strip().split('\n')
    temp_table = []
    in_table = False

    def is_separator(row):
        return all(cell.strip().startswith('-') for cell in row)

    def flush_table():
        nonlocal temp_table
        if not temp_table:
            return
        table_data = []
        for row in temp_table:
            split_row = [cell.strip() for cell in re.split(r'\s*\|\s*', row.strip('|'))]
            if not is_separator(split_row):
                table_data.append(split_row)
        if table_data:
            table = Table(table_data, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ]))
            story.append(table)
            story.append(Spacer(1, 0.2 * inch))
        temp_table = []

    for line in lines:
        if re.match(r'^\s*\|.*\|\s*$', line.strip()):
            in_table = True
            temp_table.append(line)
        else:
            if in_table:
                flush_table()
                in_table = False

            if line.startswith('### '):
                story.append(Paragraph(line[4:], styles['h3']))
            elif line.startswith('## '):
                story.append(Paragraph(line[3:], styles['h2']))
            elif line.startswith('- '):
                story.append(Paragraph(line[2:], bullet_style))
            elif line.strip() == "---":
                story.append(HRFlowable(width="100%", thickness=1, color=black,
                                        spaceAfter=12, spaceBefore=12))
            elif line.strip():
                # Bold and italic formatting
                line = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line)
                line = re.sub(r'\*(.*?)\*', r'<i>\1</i>', line)
                story.append(Paragraph(line, styles['Normal']))
            else:
                story.append(Spacer(1, 0.1 * inch))

    if in_table:
        flush_table()

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# --- MODIFIED: Investment advice function with Goal-Based and Economic Context ---
def generate_investment_advice(portfolio_context, market_context, investment_amount, goal_context, economic_context):
    system_prompt = (
        "You are a trusted, SEBI-compliant Indian investment advisor. Your job is to help the client understand exactly "
        "what they should do with their investments in simple language, with real examples, justifications, and expected returns. "
        "Always back your suggestions with current data from reliable Indian sources like Economic Times, Moneycontrol, AMFI, Screener, and Value Research. "
        "Be specific about what to invest in (e.g., 'Axis Midcap Fund', 'Tata Elxsi', 'LIC IPO') and avoid generalities. "
        "If available, use current headlines or sector analysis to support your advice. Your goal is to explain like a mentor, not a machine."
    )
    # The prompt is MODIFIED to integrate the new features without removing original instructions.
    generation_prompt = f"""
    SYSTEM PROMPT: {system_prompt}

    CLIENT INPUT:
    - **Portfolio & Risk Profile:** {portfolio_context}
    - **Client's Financial Goal:** {goal_context}
    - **Client's Stated Monthly Investment Capacity:** ₹{investment_amount:,}
    - **General Market & Investment Ideas:** {market_context}
    - **Upcoming Economic Events:** {economic_context}

    ---
    YOUR TASK:
    Your primary objective is to create a clear, actionable plan to help the client achieve their specific financial goal. Structure your response EXACTLY as follows:

    ### **1. Goal Feasibility & Strategy**
    Start by analyzing the client's goal. Compare their **stated monthly capacity** with the **required SIP** mentioned in their goal details. State clearly if the goal is on track, ambitious, or at risk. Define a high-level investment strategy (e.g., "aggressive growth," "balanced," "capital preservation") that is appropriate for their goal's time horizon Suggest some investment plan according to their capacity to achieve the goal 

    ### **2. Portfolio Health Check (for the Goal)**
    Give a score out of 10 on how well the *current* portfolio is aligned with achieving their stated financial goal. Briefly highlight strengths (e.g., "good allocation to growth sectors") and risks (e.g., "over-concentration in a single stock").

    ### **3. Holdings Review**
    Review their existing holdings. Use this exact table structure. The "Action" should be based on whether the holding helps or hinders their goal.
    | Holding | Action (Hold/Sell/Reduce) | Rationale (in the context of the goal) |
    |---------|--------|-----------|
    | [HDFC Bank](link) | Hold | Large-cap stability is crucial for the long-term goal. |

    ### **4. New Investment Plan (to Achieve the Goal)**
    This is the core of your advice. Using the **General Market & Investment Ideas** provided, construct a specific portfolio of stocks and mutual funds to invest the client's monthly SIP in. Be very specific.
    - **Asset Allocation:** Specify the percentage split (e.g., 60% Equity, 30% Debt, 10% Gold).
    - **Specific Recommendations:** Name the exact stocks/funds.
    - **Visualize the Goal:** Create a growth projection table based on the **required SIP** to show how they can reach their target corpus.
    *Goal Projection (with ₹{goal_context.get('required_sip', 0):,} Monthly SIP at ~12% CAGR)*
    | Period      | Estimated Corpus |
    |-------------|------------------|
    | 5 Years     | ₹[Amount]        |
    | 10 Years    | ₹[Amount]        |
    | {goal_context.get('time_horizon', 0)} Years | ₹{goal_context.get('target_amount', 0):,} |

    ### **5. Pre-IPO Watchlist**
    Mention any known upcoming IPOs that might interest the client and why, keeping their goal in mind.

    ### **6. Market Trends & Economic Outlook**
    Briefly summarize 1-2 key market trends. Mention how the **Upcoming Economic Events** (like RBI policy or inflation data) could impact the client's investment strategy in the short to medium term.

    ### **7. Final Advice & Reminder**
    Give 2-3 crisp, closing sentences on what the client should focus on to stay on track with their goal. Include the standard disclaimer below.
    ---
    📌 *Disclaimer:*
    This is AI-generated content for educational purposes. Please consult a SEBI-registered financial advisor before acting. Market risks apply.
    """
    with st.spinner("AI is crafting your personalized goal-based plan..."):
        try:
            response = Settings.llm.complete(generation_prompt)
            return str(response)
        except Exception as e:
            st.error(f"An error occurred while generating the advice: {e}")
            return None


# --- MODIFIED: Main UI Function to include new features ---
def stock_advisor_ui():
    """The main Streamlit UI for the Stock Advisor feature."""
    st.title("🎯 AI Goal-Based Financial Planner")
    st.caption("Powered by Groq Llama3 with Real-Time Data and Personalized Investment Plans.")
    st.warning(
        "**Disclaimer:** This tool is for educational purposes only. Always consult a SEBI-registered financial advisor.")

    # Initialize session state
    if "investment_report" not in st.session_state:
        st.session_state.investment_report = None

    with st.container(border=True):
        st.subheader("Step 1: Upload Your Portfolio PDF")
        uploaded_files = st.file_uploader(
            "Upload your portfolio statement (and optionally, risk profile)",
            type="pdf",
            accept_multiple_files=True,
            label_visibility="collapsed"
        )

        st.subheader("Step 2: Define Your Financial Goal")
        c1, c2, c3 = st.columns(3)
        with c1:
            goal_description = st.text_input("Goal Name", "Retirement")
        with c2:
            target_amount = st.number_input("Target Corpus (₹)", min_value=100000, value=10000000, step=100000,
                                            format="%d")
        with c3:
            time_horizon = st.number_input("Time Horizon (Years)", min_value=1, max_value=50, value=20)

        st.subheader("Step 3: Your Monthly Investment Capacity")
        investment_amount = st.number_input(
            "Enter your monthly SIP amount (₹)",
            min_value=1000,
            max_value=1000000,
            value=25000,
            step=1000,
            label_visibility="collapsed"
        )

    # --- NEW: Economic Calendar UI ---
    with st.expander("📅 View Upcoming Economic Events"):
        st.write("Key events that may impact the Indian market, fetched from web search results.")
        _, events = fetch_economic_calendar_events()
        if not events:
            st.info("Could not fetch economic event data at this time.")
        else:
            for event in events:
                with st.container(border=True):
                    c1, c2 = st.columns([0.8, 4])
                    with c1:
                        if event['impact'] == "High":
                            st.markdown("<p style='text-align: center; font-size: 28px;'>🔴</p>", unsafe_allow_html=True)
                        else:
                            st.markdown("<p style='text-align: center; font-size: 28px;'>🟡</p>", unsafe_allow_html=True)
                    with c2:
                        st.markdown(f"**{event['title']}**")
                        st.caption(f"Date: {event['date']} | Impact: {event['impact']} | [Read more]({event['link']})")

    st.divider()

    if st.button("Generate My Financial Plan", type="primary", use_container_width=True):
        if not uploaded_files:
            st.error("Please upload at least one PDF file to begin analysis.")
            return

        portfolio_context = extract_text_from_uploads(uploaded_files)
        if not portfolio_context.strip():
            st.error("Could not extract any text from the uploaded PDFs.")
            return

        market_context = get_comprehensive_market_data()
        economic_context, _ = fetch_economic_calendar_events()

        required_sip = calculate_required_sip(target_amount, time_horizon)
        goal_context = {
            "description": goal_description,
            "target_amount": target_amount,
            "time_horizon": time_horizon,
            "required_sip": required_sip,
        }

        st.session_state.investment_report = generate_investment_advice(portfolio_context, market_context,
                                                                        investment_amount, goal_context,
                                                                        economic_context)

    # Display the report and download button
    if st.session_state.investment_report:
        st.subheader("Your Personalized Financial Plan")
        advice_text = st.session_state.investment_report
        st.markdown(advice_text, unsafe_allow_html=True)
        st.divider()
        pdf_data = create_report_pdf(advice_text)
        st.download_button(
            label="📥 Download Plan as PDF",
            data=pdf_data,
            file_name="investment_plan.pdf",
            mime="application/pdf",
            use_container_width=True
        )


# Main execution block
if __name__ == "__main__":
    stock_advisor_ui()