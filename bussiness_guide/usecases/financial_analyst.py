import streamlit as st
import requests
import fitz  # PyMuPDF
import pandas as pd
import plotly.graph_objects as go
import json
import os
import re

# === API KEYS ===
# It's recommended to manage API keys securely, e.g., via Streamlit secrets
# Ensure you have set these as environment variables or replace the placeholders.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "YOUR_GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_NAME = "llama3-8b-8192"

SERPER_API_KEY = os.environ.get("SERPER_API_KEY", "YOUR_SERPER_API_KEY")

ELEVEN_API_KEY = "sk_3d174b3e1635af785c70a3cf1ee1eeda8531586c8c7b1a88"
ELEVEN_VOICE_ID = "FGY2WhTYpPnrIDTdsKH5"
ELEVEN_API_URL = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE_ID}"


def read_pdf_content(file_bytes):
    try:
        doc = fitz.open("pdf", file_bytes)
        text = "".join(page.get_text() for page in doc)
        return text.strip()
    except Exception as e:
        st.error(f"⚠️ Failed to read PDF with PyMuPDF: {e}")
        return None


def call_groq_model(prompt, is_json=False):
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "You are a helpful business assistant."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3
    }
    if is_json:
        payload["response_format"] = {"type": "json_object"}

    try:
        response = requests.post(GROQ_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    except Exception as e:
        st.error(f"Failed to call Groq API: {e}")
        return None


def extract_key_figures_with_ai(text, doc_type):
    fields_to_extract = ""
    if doc_type == "Profit & Loss Statement":
        fields_to_extract = "'totalRevenue', 'totalExpenses', 'netProfit'"
    elif doc_type == "Balance Sheet":
        fields_to_extract = "'totalAssets', 'totalLiabilities', 'totalEquity', 'currentAssets', 'currentLiabilities', 'borrowings', 'debtors', 'inventory'"
    elif doc_type == "Cash Flow Statement":
        fields_to_extract = "'cashFromOperations', 'cashFromInvesting', 'cashFromFinancing', 'netChangeInCash'"

    prompt = f"""
    From the financial document text below, extract the numerical values for the following fields: {fields_to_extract}.
    Please parse the numbers and return them as a valid JSON object. The keys must be in camelCase as specified.
    If a value is not found, set it to null.

    TEXT:
    ---
    {text}
    ---
    """
    st.info("🤖 AI is attempting to extract key financial figures from the text...")
    response = call_groq_model(prompt, is_json=True)
    if response:
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            st.error("AI returned an invalid JSON. Proceeding with text summary only.")
            return None
    return None


def get_sector_trends(sector):
    if not SERPER_API_KEY or SERPER_API_KEY == "YOUR_SERPER_API_KEY":
        return "⚠️ Serper API key not configured. Skipping sector trends."
    url = "https://google.serper.dev/search"
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    payload = {"q": f"latest financial trends in {sector} sector India"}
    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        results = response.json().get("organic", [])
        return "\n".join(
            [f"- {item.get('snippet', 'No snippet available.')} (Source: {item.get('link')})" for item in results[:3]]
        )
    except Exception as e:
        return f"⚠️ Failed to fetch trends: {e}"


@st.cache_data(show_spinner=False)
def generate_audio_with_elevenlabs(text):
    if not ELEVEN_API_KEY or ELEVEN_API_KEY == "YOUR_ELEVENLABS_API_KEY":
        st.warning("🎤 ElevenLabs API key not configured. Audio generation disabled.")
        return None
    headers = {"xi-api-key": ELEVEN_API_KEY, "Content-Type": "application/json"}
    payload = {"text": text, "voice_settings": {"stability": 0.4, "similarity_boost": 0.75}}
    try:
        response = requests.post(ELEVEN_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        return response.content
    except Exception as e:
        st.error(f"🎤 Failed to generate audio: {e}")
        return None


def _get_numeric_value(value):
    if value is None: return 0
    if isinstance(value, list): return sum(v for v in value if isinstance(v, (int, float)))
    if isinstance(value, (int, float)): return value
    try:
        cleaned_value = re.sub(r'[₹,$\s]', '', str(value))
        return float(cleaned_value)
    except (ValueError, TypeError):
        return 0


# --- MODIFIED AND CORRECTED FUNCTION ---
def calculate_and_display_kpis(data, doc_type):
    """
    Calculates and displays relevant KPIs based on the document type and extracted data.
    This function is improved to show direct figures and use a more robust layout.
    """
    st.subheader("📊 Key Performance Indicators (KPIs)")
    kpis = {}

    # --- Determine which KPIs to calculate based on document type ---
    if doc_type == "Profit & Loss Statement":
        # Display direct figures first
        if data.get('totalRevenue') is not None:
            revenue = _get_numeric_value(data.get('totalRevenue'))
            kpis['Total Revenue'] = f"₹{revenue:,.0f}"
        if data.get('netProfit') is not None:
            profit = _get_numeric_value(data.get('netProfit'))
            kpis['Net Profit'] = f"₹{profit:,.0f}"
        # Then, display calculated ratios
        if data.get('totalRevenue') is not None and data.get('netProfit') is not None:
            revenue = _get_numeric_value(data.get('totalRevenue'))
            profit = _get_numeric_value(data.get('netProfit'))
            if revenue > 0:
                kpis['Net Profit Margin'] = f"{(profit / revenue) * 100:.2f}%"

    elif doc_type == "Balance Sheet":
        if data.get('totalAssets') is not None:
            kpis['Total Assets'] = f"₹{_get_numeric_value(data.get('totalAssets')):,.0f}"
        if data.get('totalLiabilities') is not None:
            kpis['Total Liabilities'] = f"₹{_get_numeric_value(data.get('totalLiabilities')):,.0f}"
        if data.get('currentAssets') is not None and data.get('currentLiabilities') is not None:
            current_assets = _get_numeric_value(data.get('currentAssets'))
            current_liabilities = _get_numeric_value(data.get('currentLiabilities'))
            kpis['Working Capital'] = f"₹{current_assets - current_liabilities:,.0f}"
        if data.get('totalAssets') is not None and data.get('totalLiabilities') is not None:
            assets = _get_numeric_value(data.get('totalAssets'))
            liabilities = _get_numeric_value(data.get('totalLiabilities'))
            if assets > 0:
                kpis['Debt to Asset Ratio'] = f"{liabilities / assets:.2f}"

    elif doc_type == "Cash Flow Statement":
        if data.get('cashFromOperations') is not None:
            kpis['Cash from Operations'] = f"₹{_get_numeric_value(data.get('cashFromOperations')):,.0f}"
        if data.get('cashFromInvesting') is not None:
            kpis['Cash from Investing'] = f"₹{_get_numeric_value(data.get('cashFromInvesting')):,.0f}"
        if data.get('cashFromFinancing') is not None:
            kpis['Cash from Financing'] = f"₹{_get_numeric_value(data.get('cashFromFinancing')):,.0f}"

    # --- Robust KPI Display Logic ---
    if kpis:
        kpi_items = list(kpis.items())
        # Use fewer columns per row to give each KPI more space
        MAX_COLS_PER_ROW = 2

        for i in range(0, len(kpi_items), MAX_COLS_PER_ROW):
            chunk = kpi_items[i:i + MAX_COLS_PER_ROW]
            # **CRITICAL FIX**: Base the number of columns on the number of items in the current row
            cols = st.columns(len(chunk))

            for j, (key, value) in enumerate(chunk):
                # Check if the value is meaningful before displaying
                if value not in ["₹0", "0.00%", "0.00"]:
                    cols[j].metric(label=key, value=value)
    else:
        st.info("Not enough structured data to calculate KPIs for this document type.")


def create_visuals(data, doc_type):
    st.subheader("📈 Visualizations")

    if doc_type == "Profit & Loss Statement":
        revenue = _get_numeric_value(data.get('totalRevenue'))
        expenses = _get_numeric_value(data.get('totalExpenses'))
        profit = _get_numeric_value(data.get('netProfit'))
        if revenue and profit:
            if not expenses and revenue and profit:
                expenses = revenue - profit
            fig = go.Figure(go.Waterfall(
                name="P&L", orientation="v", measure=["absolute", "relative", "total"],
                x=["Total Revenue", "Total Expenses", "Net Profit"],
                text=[f"₹{x:,.0f}" for x in [revenue, -expenses, profit]],
                y=[revenue, -expenses, profit],
                connector={"line": {"color": "rgb(63, 63, 63)"}}
            ))
            fig.update_layout(title="Profit & Loss Waterfall", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Not enough structured data for P&L visualization.")

    elif doc_type == "Balance Sheet":
        assets = _get_numeric_value(data.get('totalAssets'))
        liabilities = _get_numeric_value(data.get('totalLiabilities'))
        equity = _get_numeric_value(data.get('totalEquity'))
        if assets and liabilities and equity:
            fig = go.Figure(data=[
                go.Pie(labels=['Total Liabilities', 'Total Equity'], values=[liabilities, equity], hole=.3,
                       textinfo='label+percent')])
            fig.update_layout(title=f"Assets (₹{assets:,.0f}) = Liabilities + Equity")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Not enough structured data for Balance Sheet visualization.")

    elif doc_type == "Cash Flow Statement":
        ops = _get_numeric_value(data.get('cashFromOperations'))
        inv = _get_numeric_value(data.get('cashFromInvesting'))
        fin = _get_numeric_value(data.get('cashFromFinancing'))
        net_change = _get_numeric_value(data.get('netChangeInCash'))
        if not net_change and all([ops, inv, fin]):
            net_change = ops + inv + fin
        if any([ops, inv, fin]):
            fig = go.Figure(go.Waterfall(
                name="Cash Flow", orientation="v", measure=["relative", "relative", "relative", "total"],
                x=["Operating", "Investing", "Financing", "Net Change in Cash"],
                text=[f"₹{x:,.0f}" for x in [ops, inv, fin, net_change]],
                y=[ops, inv, fin, net_change],
                connector={"line": {"color": "rgb(63, 63, 63)"}},
            ))
            fig.update_layout(title="Cash Flow Activities", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Not enough structured data for Cash Flow visualization.")


def financial_analyst_ui():
    st.set_page_config(page_title="Financial Analyzer", layout="wide", page_icon="📊")
    st.header("📊 Financial Report Analyzer")
    st.write("Upload a financial document to get a plain-English summary, audio breakdown, KPIs, and charts.")

    doc_type = st.selectbox("📄 Select document type",
                            ["Profit & Loss Statement", "Balance Sheet", "Cash Flow Statement"])

    SECTOR_OPTIONS = [
        "Select a sector...", "Information Technology", "Healthcare & Medical", "Finance & Banking",
        "Manufacturing & Industrial", "Retail & Consumer Goods", "Real Estate & Construction",
        "Logistics & Transportation"
    ]
    sector = st.selectbox("🏭 Select your company’s sector", SECTOR_OPTIONS)

    pdf_file = st.file_uploader("📂 Upload your financial document (PDF)", type="pdf")

    is_ready_for_analysis = bool(sector and sector != "Select a sector..." and pdf_file)

    if not is_ready_for_analysis:
        st.info("ℹ️ Please select a sector and upload a PDF to enable the analysis.")

    if st.button("Analyze Document", disabled=not is_ready_for_analysis):
        with st.spinner("🔍 Analyzing your document... This may take a moment."):
            file_bytes = pdf_file.getvalue()
            pdf_text = read_pdf_content(file_bytes)
            if not pdf_text:
                st.error("Could not read any text from the PDF. Please check the file.")
                return

            key_figures = extract_key_figures_with_ai(pdf_text, doc_type)
            sector_trends = get_sector_trends(sector)

            if doc_type == "Profit & Loss Statement":
                doc_type_instruction = "Explain the company's income, expenses, and profit."
            elif doc_type == "Balance Sheet":
                doc_type_instruction = "Explain what the company owns (assets) and owes (liabilities)."
            elif doc_type == "Cash Flow Statement":
                doc_type_instruction = "Explain how cash flows into and out of the company from operations, investing, and financing."

            prompt = f"""
You are a personal financial assistant for an MSME owner who is not an expert in finance.
The company's financial data from a {doc_type} is below:
{pdf_text}

The company is in the **{sector}** sector.

Your job is to explain the document. {doc_type_instruction}
- Use simple analogies (e.g., comparing it to a small shop's finances).
- Avoid jargon. Clearly explain key terms based on the document type.
- Conclude with a friendly summary of the company's financial position based on the data.

Next, in a separate section titled '📉 Market Trends in the {sector} Sector', summarize the key points from the trend data below, making sure to include the source links for each point.
{sector_trends}
"""
            summary_text = call_groq_model(prompt)

            st.session_state.summary_text = summary_text
            st.session_state.key_figures = key_figures
            st.session_state.doc_type = doc_type
            st.session_state.ran_analysis = True

    if st.session_state.get('ran_analysis'):
        st.subheader("💡 Analysis Results")

        if st.session_state.key_figures:
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown(st.session_state.summary_text)
            with col2:
                with st.container(border=True):
                    # --- CORRECTED FUNCTION CALL ---
                    calculate_and_display_kpis(st.session_state.key_figures, st.session_state.doc_type)
                    st.markdown("---")
                    create_visuals(st.session_state.key_figures, st.session_state.doc_type)
        else:
            st.markdown(st.session_state.summary_text)
            st.info("Could not extract structured data for KPIs and Visuals, but here is the text summary.")

        st.subheader("🔊 Audio Summary")
        st.write("Listen to a voice breakdown of the financial summary.")
        with st.spinner("🎧 Generating audio..."):
            audio_content = generate_audio_with_elevenlabs(st.session_state.summary_text)
            if audio_content:
                st.audio(audio_content, format="audio/mpeg")
                st.download_button(
                    label="🔊 Download Summary as Audio",
                    data=audio_content,
                    file_name="financial_summary.mp3",
                    mime="audio/mpeg"
                )


if __name__ == "__main__":
    if 'ran_analysis' not in st.session_state:
        st.session_state.ran_analysis = False
    financial_analyst_ui()