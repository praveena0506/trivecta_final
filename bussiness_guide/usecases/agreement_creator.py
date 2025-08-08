
import streamlit as st
from groq import Groq
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
import re
import tempfile
import os
from PIL import Image
from streamlit_drawable_canvas import st_canvas
from datetime import datetime

# --- Configuration ---
# It's recommended to set the API key as an environment variable
# For local testing, you can uncomment and set it here.
# os.environ["GROQ_API_KEY"] = "YOUR_GROQ_API_KEY_HERE"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
MODEL_NAME = "llama3-8b-8192"


def clean_ai_output(text):
    """Removes conversational fluff from the start and end of the AI's output."""
    text = text.replace('**', '')
    lines = text.strip().split('\n')
    start_index = 0
    # Find the first real line of the agreement (usually a title in caps)
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if line_stripped and line_stripped == line_stripped.upper() and 5 < len(line_stripped) < 100:
            start_index = i
            break
    end_index = len(lines)
    # Find where conversational closing remarks begin
    for i in range(len(lines) - 1, -1, -1):
        line_lower = lines[i].lower()
        if any(phrase in line_lower for phrase in
               ["i hope this", "please review", "let me know", "sincerely", "best regards"]):
            end_index = i
        else:
            break  # Stop when we hit the last line of the actual agreement
    return '\n'.join(lines[start_index:end_index]).strip()


def translate_text_with_groq(text, target_lang_code):
    """Translates the given text to the target language using the Groq API."""
    prompt = f"Please translate the following legal agreement text into {target_lang_code}. Maintain the formatting and legal tone. Provide only the translated text.\n\n{text}"
    try:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"Translation failed: {e}")
        return text


def save_to_docx(text, party_a_name, party_b_name, place, date_str, logo_a_path=None, logo_b_path=None, sig_a_path=None,
                 sig_b_path=None):
    """Saves the agreement text and images into a formatted DOCX file."""
    try:
        doc = Document()
        # Set page format to A4 and margins
        section = doc.sections[0]
        section.page_height = Inches(11.69)
        section.page_width = Inches(8.27)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)

        # Set default font
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Times New Roman'
        font.size = Pt(11)

        # --- Improved Logo Placement ---
        if logo_a_path or logo_b_path:
            logo_table = doc.add_table(rows=1, cols=2)
            logo_table.width = Inches(6.27)  # Page width minus margins

            # Left cell for Party A's logo
            cell_a = logo_table.cell(0, 0)
            if logo_a_path:
                p_a = cell_a.paragraphs[0]
                run_a = p_a.add_run()
                run_a.add_picture(logo_a_path, width=Inches(1.25))

            # Right cell for Party B's logo
            cell_b = logo_table.cell(0, 1)
            if logo_b_path:
                p_b = cell_b.paragraphs[0]
                p_b.alignment = WD_ALIGN_PARAGRAPH.RIGHT  # Align logo to the right
                run_b = p_b.add_run()
                run_b.add_picture(logo_b_path, width=Inches(1.25))

        doc.add_paragraph("\n")  # Spacing after logos

        paragraphs = text.strip().split('\n')

        # Add title
        if paragraphs:
            title_text = paragraphs[0].strip()
            title_p = doc.add_paragraph()
            title_run = title_p.add_run(title_text)
            title_run.bold = True
            title_run.font.size = Pt(14)
            title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph()

        # Add main body of the agreement
        for para_text in paragraphs[1:]:
            para_text = para_text.strip()
            if not para_text:
                continue

            # ✅ CORRECTED LINE: Made the colon at the end optional with ':?$'
            is_heading = re.match(r'^\s*\d+\.\s+.*:?$', para_text)
            is_witness = "IN WITNESS WHEREOF" in para_text.upper()

            p = doc.add_paragraph()
            # Justify regular paragraphs
            if not is_heading and not is_witness:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

            run = p.add_run(para_text)
            if is_heading:
                run.bold = True
                p.paragraph_format.space_before = Pt(12)
                p.paragraph_format.space_after = Pt(4)

            # --- Improved Signature Block ---
            if is_witness:
                doc.add_paragraph(f"Signed at {place} on {date_str}.")
                doc.add_paragraph("\n")

                # Create a table for side-by-side signatures
                sig_table = doc.add_table(rows=1, cols=2)
                sig_table.width = Inches(6.27)

                # Party A signature cell
                sig_cell_a = sig_table.cell(0, 0)
                p_a_name = sig_cell_a.add_paragraph(f"Party A: {party_a_name}")
                p_a_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if sig_a_path:
                    p_a_sig = sig_cell_a.add_paragraph()
                    p_a_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_a_sig.add_run().add_picture(sig_a_path, width=Inches(2))

                # Party B signature cell
                sig_cell_b = sig_table.cell(0, 1)
                p_b_name = sig_cell_b.add_paragraph(f"Party B: {party_b_name}")
                p_b_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if sig_b_path:
                    p_b_sig = sig_cell_b.add_paragraph()
                    p_b_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_b_sig.add_run().add_picture(sig_b_path, width=Inches(2))

        temp_docx = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
        doc.save(temp_docx.name)
        return temp_docx.name
    except Exception as e:
        st.error(f"Error creating DOCX file: {e}")
        return None
def agreement_creator_ui():
    """Main function to render the Streamlit UI."""
    st.set_page_config(layout="wide", page_title="Business Agreement Generator")
    st.header("📄 Business Agreement Generator")
    st.markdown("Generate, edit, sign, and download professional business agreements in minutes.")

    with st.form("agreement_form"):
        parties = st.text_input("Parties Involved", "ABC Innovations Pvt Ltd and XYZ Solutions Corp")
        agreement_type = st.selectbox("Type of Agreement", [
            "Memorandum of Understanding (MoU)", "Non-Disclosure Agreement (NDA)",
            "Service Level Agreement (SLA)", "Partnership Agreement", "Consulting Agreement","Rental Agreement"])
        Additional_inputs = st.text_input("Aggrement Notes")
        scope = st.text_area("Scope of Work or Purpose",
                             "To collaborate on the development and marketing of a new AI-powered software product for the logistics industry.")
        duration = st.selectbox("Duration of Agreement", ["6 months", "1 year", "2 years", "Ongoing until terminated"])
        payment = st.text_input("Payment Terms (if applicable, leave blank if none)",
                                "₹10,00,000 upfront + ₹1,00,000/month")
        law = st.selectbox("Governing Law", ["the laws of India", "the laws of the State of California, USA",
                                             "the laws of England and Wales"])
        place = st.text_input("Place of Signing", "Chennai")
        date_str = st.date_input("Date of Signing").strftime("%B %d, %Y")
        language = st.selectbox("Preferred Language", ["English", "Hindi", "French", "Spanish"])
        logo_a = st.file_uploader("Upload Logo for Party A (optional)", type=["png", "jpg", "jpeg"], key="logo_a")
        logo_b = st.file_uploader("Upload Logo for Party B (optional)", type=["png", "jpg", "jpeg"], key="logo_b")
        submitted = st.form_submit_button("Generate Agreement")

    if submitted:
        if not GROQ_API_KEY:
            st.error("🚨 Groq API key is not set. Please add it to your environment variables or secrets.")
            st.stop()

        with st.spinner("Drafting your agreement... 🤖"):
            prompt = f"""
            Task: Generate a professional, legally-styled '{agreement_type}' with additional inputs '{Additional_inputs}

            **Instructions:**
            1. Generate ONLY the raw text for the agreement. Do not include markdown like '**'.
            2. The title should be in ALL CAPS.
            3. All major clauses should be numbered (e.g., 1. Definitions, 2. Scope, etc.).
            4. End the agreement with the standard "IN WITNESS WHEREOF..." clause.

            Agreement Details:
            - Parties: {parties}
            - Scope/Purpose: {scope}
            - Term: {duration}
            - Payment: {payment if payment else 'Not Applicable'}
            - Governing Law: {law}
            

            Generate the full legal document now.
            """
            try:
                client = Groq(api_key=GROQ_API_KEY)
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2
                )
                raw_output = response.choices[0].message.content
                cleaned_output = clean_ai_output(raw_output)

                if cleaned_output:
                    if language != "English":
                        with st.spinner(f"Translating to {language}..."):
                            cleaned_output = translate_text_with_groq(cleaned_output, language)
                    st.session_state.agreement_text = cleaned_output
                else:
                    st.error("Failed to generate a valid agreement. The AI output was empty after cleaning.")
            except Exception as e:
                st.error(f"An error occurred with the Groq API: {e}")

    if 'agreement_text' in st.session_state:
        st.subheader("Editable Agreement Preview")
        edited_text = st.text_area("You can edit the text below before saving:", value=st.session_state.agreement_text,
                                   height=500, key="editor")

        st.markdown("---")
        st.subheader("🖋️ Signatures")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### Party A Signature")
            sig_a = st_canvas(
                fill_color="rgba(0, 0, 0, 1)", stroke_width=2, height=150,
                background_color="#fff", drawing_mode="freedraw", key="canvas_a")
        with col2:
            st.markdown("#### Party B Signature")
            sig_b = st_canvas(
                fill_color="rgba(0, 0, 0, 1)", stroke_width=2, height=150,
                background_color="#fff", drawing_mode="freedraw", key="canvas_b")

        if st.button("📥 Save as DOCX with Signatures"):
            if sig_a.image_data is None or sig_b.image_data is None:
                st.warning("Please provide both signatures before saving.")
            else:
                with st.spinner("Processing DOCX file..."):
                    # --- Process and save temporary image files ---
                    sig_a_path = tempfile.NamedTemporaryFile(delete=False, suffix=".png").name
                    Image.fromarray(sig_a.image_data.astype('uint8')).save(sig_a_path)

                    sig_b_path = tempfile.NamedTemporaryFile(delete=False, suffix=".png").name
                    Image.fromarray(sig_b.image_data.astype('uint8')).save(sig_b_path)

                    logo_a_path = None
                    if logo_a:
                        logo_a_path = tempfile.NamedTemporaryFile(delete=False, suffix=".png").name
                        Image.open(logo_a).save(logo_a_path)

                    logo_b_path = None
                    if logo_b:
                        logo_b_path = tempfile.NamedTemporaryFile(delete=False, suffix=".png").name
                        Image.open(logo_b).save(logo_b_path)

                    # --- Safely get party names ---
                    party_list = parties.split(" and ")
                    party_a_name = party_list[0] if party_list else "Party A"
                    party_b_name = party_list[-1] if len(party_list) > 1 else "Party B"

                    # --- Generate DOCX ---
                    docx_path = save_to_docx(
                        edited_text, party_a_name, party_b_name, place, date_str,
                        logo_a_path, logo_b_path, sig_a_path, sig_b_path
                    )

                    if docx_path:
                        st.success("✅ DOCX file generated successfully!")
                        with open(docx_path, "rb") as f_docx:
                            st.download_button("Download DOCX", data=f_docx, file_name="agreement.docx",
                                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                    else:
                        st.error("File generation failed. Please check the logs.")


if __name__ == "__main__":
    agreement_creator_ui()
