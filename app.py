import streamlit as st
import re
import pdfplumber

# --- CONFIGURATION ---
st.set_page_config(
    page_title="NextCharge Pro", 
    page_icon="💳",
    layout="centered"
)

# --- CSS FOR MOBILE STYLING ---
st.markdown("""
    <style>
    .big-font { font-size:24px !important; font-weight: bold; }
    .success-box { background-color: #d4edda; padding: 20px; border-radius: 10px; border-left: 5px solid #28a745; }
    .metric-card { background-color: #f8f9fa; padding: 15px; border-radius: 8px; border: 1px solid #dee2e6; margin-bottom: 10px; }
    </style>
""", unsafe_allow_html=True)

# --- ANALYSIS ENGINE ---
def extract_text_from_pdf(uploaded_file):
    """Extracts raw text from the uploaded PDF file."""
    full_text = ""
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    full_text += extracted + "\n"
    except Exception as e:
        st.error(f"Error reading PDF: {e}")
    return full_text

def analyze_statement(text):
    results = {}
    
    # 1. NET SALES (Look for Total line or Deposit Summary)
    # Pattern: "Total" followed by Item Count then Net Sales (e.g., Total 1,592 231,275.97)
    sales_match = re.search(r"Total\s+[\d,]+\s+([\d,]+\.\d{2})", text)
    if not sales_match:
        # Backup pattern: Look for "Net Sales" column sums
        sales_match = re.search(r"Net Sales.*?([\d,]+\.\d{2})", text, re.DOTALL)
    
    results['net_sales'] = float(sales_match.group(1).replace(',', '')) if sales_match else 0.0
    
    # 2. TOTAL ITEMS (Sum of item fee counts)
    # Pattern: "PROCESSOR PER ITEM FEE ... [Count] ... [Rate] ... [Total]"
    item_counts = re.findall(r"PROCESSOR PER ITEM FEE.*?(\d+)\s+\d\.\d{4}", text)
    if not item_counts:
        # Backup: Try to find the item count in the "Total" line (Group 1 of the sales match regex if modified)
        items_match = re.search(r"Total\s+([\d,]+)\s+[\d,]+\.\d{2}", text)
        if items_match:
            results['total_items'] = int(items_match.group(1).replace(',', ''))
        else:
            results['total_items'] = 0
    else:
        results['total_items'] = sum(int(c.replace(',', '')) for c in item_counts)

    # 3. IDENTIFY DBA NAME
    dba_match = re.search(r"DBA NAME:\s*(.*)", text)
    results['dba_name'] = dba_match.group(1).strip() if dba_match else "Merchant"

    # --- CALCULATIONS (THE FORMULA) ---
    
    # A. Revenue Share Pot
    # Default Markup: 0.25% (0.0025) unless we parse differently
    markup_rate = 0.0025 
    results['rev_share_pot'] = (results['net_sales'] * markup_rate) + (results['total_items'] * 0.05)
    results['your_share'] = results['rev_share_pot'] * 0.20

    # B. Tech Savings (Waste)
    # Sum volume of all "STANDARD" or "NON QUALIFIED" rows
    standard_volume = 0.0
    lines = text.split('\n')
    keywords = ["STANDARD", "NON QUALIFIED", "NON-QUAL"]
    
    for line in lines:
        if any(k in line.upper() for k in keywords):
            # Regex to find money amounts (e.g., 14,471.59)
            amounts = re.findall(r"([\d,]+\.\d{2})", line)
            if len(amounts) >= 2:
                # Heuristic: The Volume is usually the largest number in the row
                valid_amts = []
                for a in amounts:
                    try:
                        val = float(a.replace(',', ''))
                        # Filter out year (2026) or small fees
                        if val > 100: 
                            valid_amts.append(val)
                    except:
                        pass
                if valid_amts:
                    standard_volume += max(valid_amts)
    
    misuse_match = re.search(r"VISA MISUSE FEE.*?([\d,]+\.\d{2})", text)
    misuse_fees = float(misuse_match.group(1).replace(',', '')) if misuse_match else 0.0
    
    results['tech_savings'] = (standard_volume * 0.0030) + misuse_fees

    # C. Junk Fees
    omni = re.search(r"OMNITOKEN.*?([\d,]+\.\d{2})", text)
    safer = re.search(r"SAFERPAYMENTS.*?([\d,]+\.\d{2})", text)
    
    val_omni = float(omni.group(1).replace(',', '')) if omni else 0.0
    val_safer = float(safer.group(1).replace(',', '')) if safer else 0.0
    results['junk_savings'] = val_omni + val_safer
    
    # Totals
    results['total_savings'] = results['tech_savings'] + results['junk_savings']
    
    return results

# --- APP INTERFACE ---
st.title("🚀 NextCharge Forensic Tool")
st.markdown("Upload a **WorldPay PDF Statement** to instantly calculate savings.")

uploaded_file = st.file_uploader("Choose a PDF file", type="pdf")

if uploaded_file is not None:
    with st.spinner('Analyzing Statement...'):
        # 1. Extract Text
        text_content = extract_text_from_pdf(uploaded_file)
        
        # 2. Analyze
        if len(text_content) > 100:
            data = analyze_statement(text_content)
            
            # --- DISPLAY RESULTS ---
            st.markdown(f"### 🏢 Analysis for: **{data['dba_name']}**")
            
            # Top Level Summary
            col1, col2 = st.columns(2)
            col1.metric("Monthly Net Sales", f"${data['net_sales']:,.2f}")
            col2.metric("Total Items", f"{data['total_items']:,}")
            
            st.divider()

            # SECTION 1: THE POT (YOUR INCOME)
            st.markdown("#### 💰 1. Revenue Share Potential")
            st.markdown(
                f"""
                <div class="metric-card">
                    <div><strong>Total Commission Pot:</strong> <span style="float:right">${data['rev_share_pot']:,.2f}/mo</span></div>
                    <div style="color: green; font-weight: bold; margin-top: 5px;">
                        👉 Your 20% Share: <span style="float:right">${data['your_share']:,.2f}/mo</span>
                    </div>
                    <div style="font-size: 12px; color: grey; margin-top: 5px;">*Passive income generated for you</div>
                </div>
                """, unsafe_allow_html=True
            )

            # SECTION 2: THE SAVINGS (THE PITCH)
            st.markdown("#### 📉 2. Franchisee Savings Proposal")
            st.markdown(
                f"""
                <div class="metric-card">
                    <div>Tech Optimization (Waste): <span style="float:right">${data['tech_savings']:,.2f}</span></div>
                    <div>Junk Fee Removal: <span style="float:right">${data['junk_savings']:,.2f}</span></div>
                    <hr style="margin: 10px 0;">
                    <div class="big-font">
                        Total Monthly Savings: <span style="float:right; color: #28a745;">${data['total_savings']:,.2f}</span>
                    </div>
                    <div style="text-align: right; color: grey;">${data['total_savings']*12:,.0f} per year</div>
                </div>
                """, unsafe_allow_html=True
            )

            # FINAL VERDICT
            if data['total_savings'] > data['your_share']:
                st.markdown(
                    f"""
                    <div class="success-box">
                        <strong>✅ PITCH APPROVED</strong><br>
                        The savings (${data['total_savings']:,.0f}) covers your commission cost (${data['your_share']:,.0f}) 
                        with <strong>${(data['total_savings'] - data['your_share']):,.0f} extra profit</strong> left for the merchant.
                    </div>
                    """, unsafe_allow_html=True
                )
            else:
                 st.warning("⚠️ Tight Pitch: Savings are lower than the revenue share cost. Focus on service value.")

            # Debug Option (Optional, to see raw text if things go wrong)
            with st.expander("See Raw Text (For Debugging)"):
                st.text(text_content)
                
        else:
            st.error("Could not extract text from this PDF. It might be an image scan.")
