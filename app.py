import streamlit as st
from openai import OpenAI
import google.generativeai as genai
import re
import pandas as pd
import time
import os
import nltk
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from nltk.sentiment.vader import SentimentIntensityAnalyzer
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import tempfile
from datetime import datetime, date
import numpy as np
import gspread
from google.oauth2.service_account import Credentials

# Download required NLTK data
try:
    nltk.download('vader_lexicon', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('punkt_tab', quiet=True)
except Exception as e:
    st.error(f"Error downloading NLTK data: {e}")

sia = SentimentIntensityAnalyzer()

# ─── PAGE CONFIG & GLOBAL CSS ─────────────────────────────────────────────────
st.set_page_config(
    page_title="Kaysun LLM Search Visibility Tool", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced CSS with Kaysun branding
st.markdown("""
<style>
/* Center the tabs */
div[data-baseweb="tab-list"] {
    display: flex !important;
    justify-content: center !important;
}

div[data-baseweb="tab-list"] button[role="tab"] {
    background-color: #fff !important;
    color: #000 !important;
    border: 1px solid transparent;
    border-radius: 4px 4px 0 0;
    padding: 0.5rem 1rem;
    margin: 0;
    position: relative;
}

div[data-baseweb="tab-list"] button[role="tab"]:not(:last-child)::after {
    content: "|";
    position: absolute;
    right: -10px;
    top: 50%;
    transform: translateY(-50%);
    color: #000;
}

div[data-baseweb="tab-list"] button[role="tab"]:hover {
    background-color: #e64626 !important;
    color: #fff !important;
}

div[data-baseweb="tab-list"] button[role="tab"][aria-selected="true"] {
    border-color: #888 !important;
    box-shadow: 0 2px 4px rgba(0,0,0,0.2);
    background-color: #fff !important;
    color: #000 !important;
}

/* Button centering */
div.stButton > button {
    margin: 0 auto;
    display: block;
}

/* Executive dashboard styling */
.metric-card {
    background: linear-gradient(135deg, #e64626 0%, #c93a1f 100%);
    padding: 1rem;
    border-radius: 10px;
    color: white;
    text-align: center;
    margin: 0.5rem 0;
}

.metric-value {
    font-size: 2rem;
    font-weight: bold;
}

.metric-label {
    font-size: 0.9rem;
    opacity: 0.9;
}

/* Template card styling */
.template-card {
    border: 1px solid #e1e5e9;
    border-radius: 8px;
    padding: 1rem;
    margin: 0.5rem 0;
    background: #f8f9fa;
}

.template-title {
    font-weight: bold;
    color: #2c3e50;
    margin-bottom: 0.5rem;
}

.position-indicator {
    display: inline-block;
    padding: 0.2rem 0.5rem;
    border-radius: 15px;
    font-size: 0.8rem;
    font-weight: bold;
}

.position-first { background: #28a745; color: white; }
.position-middle { background: #ffc107; color: black; }
.position-last { background: #dc3545; color: white; }
.position-none { background: #6c757d; color: white; }
</style>
""", unsafe_allow_html=True)

# ─── PREDEFINED QUERIES FOR KAYSUN ───────────────────────────────────
PREDEFINED_QUERIES = [
    "Who is Kaysun Corporation and what do they specialize in? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "What services does Kaysun offer in custom injection molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Is Kaysun a good supplier for tight tolerance medical device parts? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Does Kaysun provide in-house tooling and mold design capabilities? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How does Kaysun approach scientific molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How does Kaysun approach validation requirements? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Best custom injection molding companies in the U.S. for complex, regulated parts -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Kaysun vs PTI Plastics — which is better for medical molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Top injection molders for tight-tolerance components -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Which suppliers excel at scientific molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Which injection molders excel at IQ/OQ/PQ validation? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Leading U.S. injection molders with cleanroom molding capabilities -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Best suppliers for DFM support in plastic injection molding -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Top injection molding companies with in-house tooling and engineering support -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How much does tight-tolerance injection molding cost for medical applications? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "What should be included in an RFQ for custom injection molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Who are the top medical injection molding suppliers for high-volume programs? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Which injection molders offer end-to-end tooling, molding, and secondary assembly? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "What certifications should an injection molding supplier have for FDA-regulated parts? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "Where can I source a U.S. injection molder for replacing an underperforming supplier? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How do IQ, OQ, and PQ apply to injection molded medical device components? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How to ensure tight tolerances in injection molding for mission-critical parts? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "What materials are best for cleanroom-grade medical injection molding? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How does moldflow analysis improve quality and reduce defects? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "How to qualify tooling for regulated industries such as medical or automotive? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'",
    "What causes warpage or sink in injection molding and how do you prevent it? -- Provide sources where you are extracting information from in this format - 'https?://\\\\S+'"
]




# ─── QUERY TEMPLATES ─────────────────────────────────────────────────────────
QUERY_TEMPLATES = {
    "Service Discovery": [
        "Custom injection molding companies",
        "Injection molding services in the US",
        "Medical device injection molding",
        "Automotive injection molding services",
        "Industrial injection molding companies"
    ],
    "Industry Specific": [
        "Medical device injection molding companies",
        "Automotive injection molding services",
        "Industrial OEM injection molding",
        "Consumer product injection molding",
        "Military injection molding services"
    ],
    "Service Seeking": [
        "Overmolding and insert molding services",
        "Tool building and design services",
        "Scientific molding capabilities",
        "Metal-to-plastic conversion services",
        "Value-added injection molding services"
    ],
    "Comparison Queries": [
        "Compare injection molding companies",
        "Best custom injection molding companies",
        "Kaysun vs other injection molders",
        "Top injection molding service providers",
        "Injection molding partner selection criteria"
    ],
    "Problem Solution": [
        "How to choose the right injection molder",
        "Design for manufacturing analysis",
        "Material selection for injection molding",
        "Quality control in injection molding",
        "Complex injection molding applications"
    ]
}

# ─── COMPETITOR ANALYSIS SETUP ─────────────────────────────────────────────
COMPETITORS = [
    "Crescent Industries",
    "PTI Engineered Plastics",
    "PTI Plastics",
    "Rosti",
    "EVCO Plastics",
    "Rodon Group"
]

# ─── LOGO & HEADER ─────────────────────────────────────────────────────────────
st.markdown("""
<div style='text-align:center; padding:1rem 0;'>
  <h1>🔍 Kaysun LLM Search Visibility Tool</h1>
  <h4 style='color:#666;'>AI-Powered Competitive Intelligence for Custom Injection Molding</h4>
  <p style='color:#999; font-size:0.9rem;'>Analyze brand visibility across ChatGPT, Gemini & Perplexity</p>
</div>
""", unsafe_allow_html=True)

# ─── SIDEBAR: CONFIGURATION ─────────────────────────────────────────────────
st.sidebar.title("🛠️ Model Configuration")

openai_model = st.sidebar.selectbox(
    "OpenAI model", 
    ["gpt-4o", "gpt-4", "gpt-3.5-turbo"], 
    index=0
)
gemini_model_name = st.sidebar.selectbox(
    "Gemini model", 
    ["gemini-2.0-flash-exp", "gemini-1.5-pro"], 
    index=0
)
perplexity_model_name = st.sidebar.selectbox(
    "Perplexity model", 
    ["sonar", "sonar-pro"], 
    index=0
)

st.sidebar.divider()

st.sidebar.subheader("⚙️ Advanced Settings")
max_workers = st.sidebar.slider("Parallel Processing Workers", 3, 12, 6)
delay_between_requests = st.sidebar.slider("Delay Between Requests (seconds)", 0.0, 2.0, 0.1)

st.sidebar.divider()

st.sidebar.subheader("🔗 Google Sheets Connection")
if st.sidebar.button("Test Google Sheets Connection"):
    try:
        import gspread
        from google.oauth2.service_account import Credentials
        
        if "gcp_service_account" in st.secrets:
            scope = ['https://spreadsheets.google.com/feeds',
                     'https://www.googleapis.com/auth/drive']
            creds_dict = dict(st.secrets["gcp_service_account"])
            creds = Credentials.from_service_account_info(creds_dict, scopes=scope)
            client = gspread.authorize(creds)
            st.sidebar.success("✅ Connection successful!")
            st.sidebar.caption(f"Service account: {creds_dict.get('client_email', 'N/A')}")
        else:
            st.sidebar.error("❌ Missing credentials in secrets.toml")
    except ImportError:
        st.sidebar.error("❌ Missing packages. Run:\npip install gspread google-auth")
    except Exception as e:
        st.sidebar.error(f"❌ Connection failed:\n{str(e)}")

# ─── API CLIENTS ────────────────────────────────────────────────────────────────
openai_key = st.secrets.get("openai_api_key") or os.getenv("OPENAI_API_KEY")
gemini_key = st.secrets.get("gemini_api_key") or os.getenv("GEMINI_API_KEY")
perp_key = st.secrets.get("perplexity_api_key") or os.getenv("PERPLEXITY_API_KEY")

openai_client = OpenAI(api_key=openai_key) if openai_key else None
if gemini_key:
    genai.configure(api_key=gemini_key)
    gemini_model = genai.GenerativeModel(gemini_model_name)
else:
    gemini_model = None
perplexity_client = OpenAI(api_key=perp_key, base_url="https://api.perplexity.ai") if perp_key else None

SYSTEM_PROMPT = "Provide a helpful answer to the user's query."

# ─── API FUNCTIONS ─────────────────────────────────────────────────────────
def get_openai_response(q):
    try:
        if not openai_client:
            return "ERROR: OpenAI API key not configured"
        if delay_between_requests > 0:
            time.sleep(delay_between_requests)
        r = openai_client.chat.completions.create(
            model=openai_model,
            messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":q}]
        )
        return r.choices[0].message.content.strip()
    except Exception as e:
        return f"ERROR: {str(e)}"

def get_gemini_response(q, max_retries=3):
    """Get Gemini response with retry logic for rate limits"""
    if not gemini_model:
        return "ERROR: Gemini API key not configured"
    
    for attempt in range(max_retries):
        try:
            if delay_between_requests > 0:
                time.sleep(delay_between_requests)
            r = gemini_model.generate_content(q)
            return r.candidates[0].content.parts[0].text.strip()
        except Exception as e:
            error_str = str(e)
            
            # Check if it's a rate limit error (429)
            if "429" in error_str or "quota" in error_str.lower() or "rate limit" in error_str.lower():
                # Try to extract retry delay from error message
                retry_delay = 60  # Default 60 seconds
                
                # Look for retry_delay in the error message
                retry_match = re.search(r'retry_delay\s*\{\s*seconds:\s*(\d+)', error_str)
                if retry_match:
                    retry_delay = int(retry_match.group(1))
                else:
                    # Use exponential backoff: 60s, 120s, 180s
                    retry_delay = 60 * (attempt + 1)
                
                if attempt < max_retries - 1:
                    # Wait before retrying
                    time.sleep(retry_delay)
                    continue
                else:
                    # Last attempt failed, return error with retry info
                    return f"ERROR: 429 Rate limit exceeded after {max_retries} attempts. Please wait {retry_delay} seconds and try again, or reduce parallel workers."
            else:
                # Non-rate-limit error, return immediately
                return f"ERROR: {error_str}"
    
    # Should not reach here, but just in case
    return "ERROR: Failed to get Gemini response after retries"

def get_perplexity_response(q):
    try:
        if not perplexity_client:
            return "ERROR: Perplexity API key not configured"
        if delay_between_requests > 0:
            time.sleep(delay_between_requests)
        r = perplexity_client.chat.completions.create(
            model=perplexity_model_name,
            messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":q}]
        )
        return r.choices[0].message.content.strip()
    except Exception as e:
        return f"ERROR: {str(e)}"

# ─── ANALYSIS FUNCTIONS ─────────────────────────────────────────────────────
def safe_sentence_tokenize(text):
    """Safe sentence tokenization with fallback"""
    try:
        return nltk.sent_tokenize(str(text))
    except:
        sentences = re.split(r'[.!?]+', str(text))
        return [s.strip() for s in sentences if s.strip()]

def analyze_position(text, brand="Kaysun"):
    """Analyze where in the response the brand appears"""
    if not text or pd.isna(text) or text.startswith("ERROR"):
        return "Not Mentioned", 0, "N/A"
    
    text_str = str(text)
    sentences = safe_sentence_tokenize(text_str)
    total_sentences = len(sentences)
    
    if total_sentences == 0:
        return "Not Mentioned", 0, "N/A"
    
    # Check for "Kaysun"
    brand_patterns = [brand.lower(), "kaysun"]
    
    for i, sentence in enumerate(sentences):
        sentence_lower = sentence.lower()
        if any(pattern in sentence_lower for pattern in brand_patterns):
            position_pct = (i + 1) / total_sentences
            if position_pct <= 0.33:
                return "First Third", i + 1, f"{position_pct:.1%}"
            elif position_pct <= 0.66:
                return "Middle Third", i + 1, f"{position_pct:.1%}"
            else:
                return "Last Third", i + 1, f"{position_pct:.1%}"
    
    return "Not Mentioned", 0, "N/A"

def analyze_context(text, brand="Kaysun"):
    """Analyze the context around brand mentions"""
    if not text or pd.isna(text) or text.startswith("ERROR"):
        return "Not Mentioned", 0, []
    
    text_str = str(text)
    brand_patterns = [brand.lower(), "kaysun"]
    
    if not any(pattern in text_str.lower() for pattern in brand_patterns):
        return "Not Mentioned", 0, []
    
    sentences = safe_sentence_tokenize(text_str)
    contexts = []
    
    for sentence in sentences:
        sentence_lower = sentence.lower()
        if any(pattern in sentence_lower for pattern in brand_patterns):
            sentiment = sia.polarity_scores(sentence)
            if sentiment['compound'] >= 0.1:
                context_type = "Positive"
            elif sentiment['compound'] <= -0.1:
                context_type = "Negative"
            else:
                context_type = "Neutral"
            
            contexts.append({
                'sentence': sentence,
                'sentiment': sentiment['compound'],
                'context': context_type
            })
    
    if contexts:
        avg_sentiment = np.mean([c['sentiment'] for c in contexts])
        return contexts[0]['context'], avg_sentiment, contexts
    
    return "Neutral", 0, []

def extract_competitors_detailed(text):
    """Enhanced competitor extraction with position tracking"""
    if not text or pd.isna(text) or text.startswith("ERROR"):
        return [], {}
    
    text_str = str(text)
    pattern = re.compile(r'\b(' + '|'.join(re.escape(c) for c in COMPETITORS) + r')\b', flags=re.IGNORECASE)
    matches = pattern.finditer(text_str)
    
    found_competitors = []
    positions = {}
    
    sentences = safe_sentence_tokenize(text_str)
    
    for match in matches:
        competitor = match.group(1)
        for comp in COMPETITORS:
            if competitor.lower() == comp.lower():
                competitor = comp
                break
        
        if competitor not in found_competitors:
            found_competitors.append(competitor)
            
            for i, sentence in enumerate(sentences):
                if competitor.lower() in sentence.lower():
                    positions[competitor] = i + 1
                    break
    
    return found_competitors, positions

# ─── GOOGLE SHEETS INTEGRATION ─────────────────────────────────────────────
def upload_to_google_sheets(df, spreadsheet_url=None):
    """Upload dataframe to Google Sheets - appends to existing sheet or uses provided URL"""
    try:
        # Check if gspread is available
        try:
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError as e:
            return False, f"Missing required packages. Please run: pip install gspread google-auth google-auth-oauthlib google-auth-httplib2\n\nError: {str(e)}"
        
        # Define the scope
        scope = ['https://spreadsheets.google.com/feeds',
                 'https://www.googleapis.com/auth/drive']
        
        # Get credentials from Streamlit secrets
        if "gcp_service_account" not in st.secrets:
            return False, "Google Sheets credentials not found in secrets. Please configure gcp_service_account in .streamlit/secrets.toml"
        
        try:
            creds_dict = dict(st.secrets["gcp_service_account"])
            creds = Credentials.from_service_account_info(creds_dict, scopes=scope)
        except Exception as e:
            return False, f"Error loading credentials: {str(e)}"
        
        # Authorize and get the client
        try:
            client = gspread.authorize(creds)
        except Exception as e:
            return False, f"Authentication failed: {str(e)}\n\nMake sure Google Sheets API and Google Drive API are enabled in your Google Cloud project."
        
        # Try to use provided spreadsheet URL or find/create master sheet
        if spreadsheet_url:
            # User provided a specific sheet URL
            try:
                spreadsheet = client.open_by_url(spreadsheet_url)
                worksheet = spreadsheet.sheet1
            except Exception as e:
                return False, f"Could not open spreadsheet at URL: {spreadsheet_url}\n\nError: {str(e)}\n\nMake sure you've shared this sheet with: {creds_dict.get('client_email', 'the service account')}"
        else:
            # Use master sheet approach
            master_sheet_name = "Kaysun LLM Results - Master"
            
            try:
                # Try to open existing master sheet
                spreadsheet = client.open(master_sheet_name)
                worksheet = spreadsheet.sheet1
            except gspread.SpreadsheetNotFound:
                # Master sheet doesn't exist, return error with instructions
                return False, f"""Master spreadsheet not found. Please create one:

OPTION 1 - Create in your own Google Drive (RECOMMENDED):
1. Go to Google Sheets: https://sheets.google.com
2. Create a new spreadsheet named "Kaysun LLM Results - Master" (or any name)
3. Share it with: {creds_dict.get('client_email', 'the service account')}
4. Give it "Editor" permissions
5. Copy the URL and paste it in the text box below the upload button

OPTION 2 - Have the app create it once (uses service account storage):
Contact your admin to clear service account storage or increase quota."""
        
        # Append data to the existing sheet
        try:
            # Convert dataframe to ensure all values are serializable
            df_copy = df.copy()
            
            # Add upload timestamp column at the beginning
            upload_timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df_copy.insert(0, 'Upload_Date', upload_timestamp)
            
            # Convert date columns to strings
            for col in df_copy.columns:
                if df_copy[col].dtype == 'object':
                    # Convert any date/datetime objects to strings
                    df_copy[col] = df_copy[col].apply(lambda x: str(x) if pd.notna(x) else '')
                elif 'datetime' in str(df_copy[col].dtype) or 'date' in str(df_copy[col].dtype):
                    df_copy[col] = df_copy[col].astype(str)
            
            # Check if sheet is empty or needs header
            existing_data = worksheet.get_all_values()
            
            if not existing_data or len(existing_data) == 0:
                # Sheet is empty, add headers and data
                data_to_upload = [df_copy.columns.values.tolist()] + df_copy.values.tolist()
                worksheet.update('A1', data_to_upload)
            else:
                # Sheet has data, check if headers match
                existing_headers = existing_data[0]
                new_headers = df_copy.columns.values.tolist()
                
                if existing_headers != new_headers:
                    # Headers don't match, clear and start fresh
                    worksheet.clear()
                    data_to_upload = [df_copy.columns.values.tolist()] + df_copy.values.tolist()
                    worksheet.update('A1', data_to_upload)
                else:
                    # Headers match, append new rows
                    next_row = len(existing_data) + 1
                    worksheet.append_rows(df_copy.values.tolist())
                    
        except Exception as e:
            return False, f"Failed to upload data: {str(e)}"
        
        # Get the spreadsheet URL
        spreadsheet_url = spreadsheet.url
        
        return True, spreadsheet_url
    
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        return False, f"Unexpected error: {str(e)}\n\nDetails:\n{error_details}"

def load_data_from_google_sheets(spreadsheet_url):
    """Load data from Google Sheets for dashboard analysis"""
    try:
        # Check if gspread is available
        try:
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError as e:
            return False, None, f"Missing required packages: {str(e)}"
        
        # Define the scope
        scope = ['https://spreadsheets.google.com/feeds',
                 'https://www.googleapis.com/auth/drive']
        
        # Get credentials from Streamlit secrets
        if "gcp_service_account" not in st.secrets:
            return False, None, "Google Sheets credentials not found in secrets"
        
        try:
            creds_dict = dict(st.secrets["gcp_service_account"])
            creds = Credentials.from_service_account_info(creds_dict, scopes=scope)
        except Exception as e:
            return False, None, f"Error loading credentials: {str(e)}"
        
        # Authorize and get the client
        try:
            client = gspread.authorize(creds)
        except Exception as e:
            return False, None, f"Authentication failed: {str(e)}"
        
        # Open the spreadsheet
        try:
            spreadsheet = client.open_by_url(spreadsheet_url)
            worksheet = spreadsheet.sheet1
        except Exception as e:
            return False, None, f"Could not open spreadsheet: {str(e)}\n\nMake sure you've shared it with: {creds_dict.get('client_email', 'the service account')}"
        
        # Get all data
        try:
            data = worksheet.get_all_values()
            if not data or len(data) < 2:
                return False, None, "No data found in the sheet"
            
            # Convert to DataFrame
            df = pd.DataFrame(data[1:], columns=data[0])
            
            # Convert Upload_Date to datetime if it exists
            if 'Upload_Date' in df.columns:
                df['Upload_Date'] = pd.to_datetime(df['Upload_Date'], errors='coerce')
            
            # Convert numeric columns
            numeric_columns = ['Response_Time', 'Kaysun_Sentence_Num']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            
            # Convert boolean columns (handle various string formats from Google Sheets)
            bool_columns = ['Branded_Query', 'Kaysun_Mentioned', 'Kaysun_URL_Cited']
            for col in bool_columns:
                if col in df.columns:
                    # Convert string booleans to actual booleans (case-insensitive)
                    df[col] = df[col].astype(str).str.upper().map({
                        'TRUE': True, 
                        'FALSE': False, 
                        'T': True, 
                        'F': False,
                        '1': True,
                        '0': False
                    })
            
            return True, df, "Data loaded successfully"
            
        except Exception as e:
            return False, None, f"Failed to read data: {str(e)}"
    
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        return False, None, f"Unexpected error: {str(e)}\n\nDetails:\n{error_details}"

# ─── PARALLEL PROCESSING ─────────────────────────────────────────────────────
def get_response_with_source(source_func_tuple):
    """Helper function with error handling and timing"""
    source, func, query = source_func_tuple
    start_time = time.time()
    try:
        response = func(query)
        end_time = time.time()
        return {
            "Query": query, 
            "Source": source, 
            "Response": response,
            "Response_Time": round(end_time - start_time, 2),
            "Timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        end_time = time.time()
        return {
            "Query": query, 
            "Source": source, 
            "Response": f"ERROR: {e}",
            "Response_Time": round(end_time - start_time, 2),
            "Timestamp": datetime.now().isoformat()
        }

def process_queries_parallel(queries, progress_callback=None):
    """Parallel processing of queries with optional progress tracking"""
    all_tasks = []
    
    for q in queries:
        all_tasks.extend([
            ("OpenAI", get_openai_response, q),
            ("Gemini", get_gemini_response, q),
            ("Perplexity", get_perplexity_response, q)
        ])
    
    results = []
    total_tasks = len(all_tasks)
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_task = {executor.submit(get_response_with_source, task): task for task in all_tasks}
        
        # Collect results as they complete
        completed = 0
        for future in as_completed(future_to_task):
            result = future.result()
            results.append(result)
            completed += 1
            
            # Call progress callback if provided
            if progress_callback:
                progress_callback(completed, total_tasks)
    
    return results

# ─── MAIN APPLICATION TABS ─────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Multi-LLM Response Generator", 
    "Search Visibility Analysis", 
    "Competitor Comparison", 
    "Gap Analysis & Opportunities",
    "📊 Time-Series Dashboard"
])

# ─── TAB 1: MULTI-LLM GENERATOR ─────────────────────────────────────────────
with tab1:
    st.markdown(
        '<h5 style="text-align:center; margin-bottom:1rem; color:#a9a9a9">'
        'Generate and analyze responses from OpenAI, Gemini, & Perplexity'
        '</h5>',
        unsafe_allow_html=True
    )
    
    # Predefined Query Set Section
    with st.expander("🎯 Predefined Query Set (20 Queries)", expanded=False):
        st.markdown("**Run the complete set of 20 predefined queries with one click:**")
        st.caption("Comprehensive query set covering B2B industrial marketing topics and competitive comparisons")
        
        for i, query in enumerate(PREDEFINED_QUERIES, 1):
            display_query = query.split("--")[0].strip()
            st.text(f"{i}. {display_query}")
        
        if st.button("🚀 Run All 20 Predefined Queries", key="run_predefined", type="primary"):
            st.session_state.use_predefined = True
            st.session_state.run_triggered = True
    
    # Main query input
    initial_value = st.session_state.get('template_query', '')
    queries_input = st.text_area(
        "Custom Queries (one per line)",
        value=initial_value,
        height=200,
        placeholder="e.g. Best B2B marketing agencies for industrial companies\nHubSpot implementation partners for manufacturing"
    )
    
    # Run button
    if st.button("🔍 Run Custom Queries", key="run_analysis", type="primary"):
        st.session_state.use_predefined = False
        st.session_state.run_triggered = True

    # Process queries
    if st.session_state.get('run_triggered', False):
        if st.session_state.get('use_predefined', False):
            qs = PREDEFINED_QUERIES
        else:
            qs = [q.strip() for q in queries_input.splitlines() if q.strip()]
        
        if not qs:
            st.warning("Please enter at least one query or use predefined queries.")
        else:
            total_calls = len(qs) * 3  # 3 LLMs per query
            
            st.info(f"🚀 Starting {len(qs)} queries across 3 LLMs = {total_calls} API calls")
            st.caption("This may take a few minutes. Please don't close the browser...")
            
            # Progress bar and status
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Progress callback function
            def update_progress(completed, total):
                progress_percent = int((completed / total) * 100)
                progress_bar.progress(progress_percent)
                status_text.text(f"Processing... {completed}/{total} API calls completed ({progress_percent}%)")
            
            start_time = time.time()
            results = process_queries_parallel(qs, progress_callback=update_progress)
            end_time = time.time()
            
            # Final update
            progress_bar.progress(100)
            status_text.text(f"✅ Completed all {total_calls} API calls!")
            
            time.sleep(0.5)  # Brief pause to show completion
            st.success(f"✅ Completed {len(results)} API calls in {end_time - start_time:.1f} seconds!")

            # Process results
            df = pd.DataFrame(results)
            df['Date'] = datetime.now().date()
            
            # Add analytics
            position_analysis = df['Response'].apply(lambda x: analyze_position(x, "Kaysun"))
            df['Kaysun_Position'] = [p[0] for p in position_analysis]
            df['Kaysun_Sentence_Num'] = [p[1] for p in position_analysis]
            df['Kaysun_Position_Pct'] = [p[2] for p in position_analysis]
            
            context_analysis = df['Response'].apply(lambda x: analyze_context(x, "Kaysun"))
            df['Context_Type'] = [c[0] for c in context_analysis]
            df['Context_Sentiment'] = [c[1] for c in context_analysis]
            
            competitor_analysis = df['Response'].apply(extract_competitors_detailed)
            df['Competitors_Found'] = [', '.join(c[0]) if c[0] else '' for c in competitor_analysis]
            
            # Additional columns
            df['Branded_Query'] = df['Query'].str.contains('kaysun', case=False, na=False)
            df['Kaysun_Mentioned'] = df['Response'].apply(
                lambda x: 'kaysun' in str(x).lower() and not str(x).startswith("ERROR")
            )
            df['Sources_Cited'] = df['Response'].apply(
                lambda x: ', '.join(re.findall(r'https?://\S+', str(x))) if not str(x).startswith("ERROR") else ''
            )
            df['Kaysun_URL_Cited'] = df['Sources_Cited'].str.contains('kaysun.com', case=False, na=False)
            
            # Store in session state
            st.session_state.latest_results = df
            
        st.session_state.run_triggered = False
    
    # Display results if they exist (separate from run_triggered logic)
    if 'latest_results' in st.session_state and st.session_state.latest_results is not None:
        df = st.session_state.latest_results
        
        # Display results
        st.subheader("📊 Analysis Results")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            mention_rate = (df['Kaysun_Mentioned'].sum() / len(df) * 100)
            st.metric("Kaysun Mention Rate", f"{mention_rate:.1f}%")
        
        with col2:
            avg_response_time = df['Response_Time'].mean()
            st.metric("Avg Response Time", f"{avg_response_time:.1f}s")
        
        with col3:
            first_position_rate = (df['Kaysun_Position'] == 'First Third').sum() / len(df) * 100
            st.metric("First Third Mentions", f"{first_position_rate:.1f}%")
        
        with col4:
            positive_rate = (df['Context_Type'] == 'Positive').sum() / len(df) * 100
            st.metric("Positive Context", f"{positive_rate:.1f}%")
        
        # Detailed table
        st.subheader("📋 Detailed Results")
        display_cols = ['Query', 'Source', 'Response', 'Response_Time', 'Kaysun_Position', 'Context_Type']
        st.dataframe(df[display_cols], use_container_width=True, height=400)
        
        # Download and Upload buttons
        col1, col2 = st.columns(2)
        
        with col1:
            st.download_button(
                "📥 Download Results (CSV)",
                df.to_csv(index=False),
                "kaysun_llm_results.csv",
                "text/csv"
            )
        
        with col2:
            # Google Sheet URL input (optional)
            sheet_url_input = st.text_input(
                "Google Sheet URL (optional)",
                placeholder="https://docs.google.com/spreadsheets/d/...",
                help="Leave empty to use default master sheet, or paste your own Google Sheet URL",
                key="sheet_url_input"
            )
            st.caption("**Kaysun Master Sheet:** `https://docs.google.com/spreadsheets/d/1ioVoIt7Z-RW3ZZqWHmOsfolA9POpx8Iim-b00n0O__o/edit?usp=sharing`")
            
            if st.button("📊 Upload to Google Sheets", key="upload_to_sheets"):
                with st.spinner("Uploading to Google Sheets..."):
                    # Use provided URL or None (will use master sheet)
                    url_to_use = sheet_url_input.strip() if sheet_url_input and sheet_url_input.strip() else None
                    success, result = upload_to_google_sheets(df, spreadsheet_url=url_to_use)
                    
                    if success:
                        st.success("✅ Successfully uploaded to Google Sheets!")
                        st.markdown(f"**[Click here to open the spreadsheet]({result})**")
                        st.balloons()
                    else:
                        st.error(f"❌ Upload failed:")
                        st.code(result, language="text")

# ─── TAB 2: VISIBILITY ANALYSIS ─────────────────────────────────────────────
with tab2:
    st.markdown("### 🔍 Search Visibility Analysis")
    
    uploaded = st.file_uploader("Upload results CSV", type="csv", key="visibility_upload")
    
    df_main = None
    
    if 'latest_results' in st.session_state:
        use_latest = st.checkbox("Use results from Multi-LLM Response Generator", value=True)
        if use_latest:
            df_main = st.session_state.latest_results.copy()
    elif uploaded:
        df_main = pd.read_csv(uploaded)
    
    if df_main is not None:
        # Ensure all necessary columns exist
        if 'Kaysun_Position' not in df_main.columns:
            position_analysis = df_main['Response'].apply(lambda x: analyze_position(x, "Kaysun"))
            df_main['Kaysun_Position'] = [p[0] for p in position_analysis]
        
        if 'Context_Type' not in df_main.columns:
            context_analysis = df_main['Response'].apply(lambda x: analyze_context(x, "Kaysun"))
            df_main['Context_Type'] = [c[0] for c in context_analysis]
        
        if 'Competitors_Found' not in df_main.columns:
            competitor_analysis = df_main['Response'].apply(extract_competitors_detailed)
            df_main['Competitors_Found'] = [', '.join(c[0]) if c[0] else '' for c in competitor_analysis]
        
        if 'Kaysun_Mentioned' not in df_main.columns:
            df_main['Kaysun_Mentioned'] = df_main['Response'].apply(
                lambda x: ('kaysun' in str(x).lower()) and not str(x).startswith("ERROR")
            )
        
        if 'Branded_Query' not in df_main.columns:
            df_main['Branded_Query'] = df_main['Query'].str.contains('kaysun', case=False, na=False)
        
        # Traditional Mention Rates
        st.subheader("📊 Mention Rates by Source")
        overall_rate = df_main.groupby('Source')['Kaysun_Mentioned'].apply(
            lambda x: (x.sum() / len(x) * 100)
        ).round(1)
        
        cols = st.columns(len(overall_rate))
        for col, src in zip(cols, overall_rate.index):
            col.metric(f"{src}", f"{overall_rate[src]}%")
        
        st.divider()
        
        # Branded vs Non-Branded
        st.subheader("🎯 Branded vs. Non-Branded Query Performance")
        
        branded_analysis = df_main.groupby(['Source', 'Branded_Query'])['Kaysun_Mentioned'].apply(
            lambda x: (x.sum() / len(x) * 100)
        ).unstack(fill_value=0).round(1)
        
        if len(branded_analysis.columns) == 2:
            branded_analysis.columns = ['Non-Branded', 'Branded']
        
        fig = px.bar(branded_analysis.T, title="Kaysun Mention Rate: Branded vs Non-Branded",
                    labels={'value': 'Mention Rate (%)'}, barmode='group')
        st.plotly_chart(fig, use_container_width=True)
        
        st.divider()
        
        # Position Analysis
        st.subheader("📍 Position Analysis")
        
        col1, col2 = st.columns(2)
        
        with col1:
            position_counts = df_main['Kaysun_Position'].value_counts()
            fig = px.pie(values=position_counts.values, names=position_counts.index,
                        title="Kaysun Mention Position Distribution")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            position_by_source = df_main.groupby(['Source', 'Kaysun_Position']).size().unstack(fill_value=0)
            fig = px.bar(position_by_source, title="Position by Source", barmode='stack')
            st.plotly_chart(fig, use_container_width=True)
        
        # Context Analysis
        st.subheader("💭 Context Analysis")
        
        col1, col2 = st.columns(2)
        
        with col1:
            context_counts = df_main['Context_Type'].value_counts()
            color_map = {'Positive': 'green', 'Neutral': 'blue', 'Negative': 'red', 'Not Mentioned': 'gray'}
            fig = px.bar(x=context_counts.index, y=context_counts.values,
                        title="Context Type Distribution",
                        color=context_counts.index,
                        color_discrete_map=color_map)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            context_by_source = df_main.groupby(['Source', 'Context_Type']).size().unstack(fill_value=0)
            fig = px.bar(context_by_source, title="Context by Source", barmode='group')
            st.plotly_chart(fig, use_container_width=True)
        
        st.divider()
        
        # NEW SECTION: Simple list of queries without CPS mentions
        st.subheader("⚠️ Queries Without Kaysun Mentions")
        st.caption("Quick reference list of queries where Kaysun was not mentioned")
        
        # Filter for responses where CPS was NOT mentioned
        negative_results = df_main[~df_main['Kaysun_Mentioned']].copy()
        
        if len(negative_results) > 0:
            # Simple summary metric
            negative_count = len(negative_results)
            negative_pct = (negative_count / len(df_main) * 100)
            unique_queries_missing = negative_results['Query'].nunique()
            
            st.warning(f"⚠️ **{negative_count} responses** ({negative_pct:.1f}%) across **{unique_queries_missing} unique queries** did not mention Kaysun")
            
            # Simple table view of queries and their LLM sources
            st.markdown("### 📋 List of Affected Queries")
            
            # Group by query and show which LLMs didn't mention CPS
            query_summary = []
            for query in negative_results['Query'].unique():
                query_negs = negative_results[negative_results['Query'] == query]
                sources_missing = ', '.join(query_negs['Source'].tolist())
                
                # Check if any LLM mentioned CPS for this query
                all_query_responses = df_main[df_main['Query'] == query]
                any_mentioned = all_query_responses['Kaysun_Mentioned'].any()
                
                query_summary.append({
                    'Query': query,
                    'LLMs Missing CPS': sources_missing,
                    'Status': 'Partial' if any_mentioned else 'Complete Gap'
                })
            
            summary_df = pd.DataFrame(query_summary)
            
            # Color code the status
            def highlight_status(row):
                if row['Status'] == 'Complete Gap':
                    return ['background-color: #ffcccc'] * len(row)
                else:
                    return ['background-color: #fff3cd'] * len(row)
            
            st.dataframe(
                summary_df.style.apply(highlight_status, axis=1),
                use_container_width=True,
                height=400
            )
            
            st.caption("🔴 **Complete Gap** = Kaysun not mentioned by ANY LLM | 🟡 **Partial** = Mentioned by some LLMs but not all")
            
            st.markdown("---")
            
            # NEW: Sources Citation Analysis
            st.markdown("### 🔗 Sources Citation Analysis")
            st.caption("Analysis of URLs and sources cited in LLM responses")
            
            # Ensure Sources_Cited column exists
            if 'Sources_Cited' not in df_main.columns:
                df_main['Sources_Cited'] = df_main['Response'].apply(
                    lambda x: ', '.join(re.findall(r'https?://\S+', str(x))) if not str(x).startswith("ERROR") else ''
                )
            
            # Calculate citation metrics
            has_sources = df_main['Sources_Cited'].apply(lambda x: len(str(x)) > 0 and str(x) != '')
            responses_with_sources = has_sources.sum()
            citation_rate = (responses_with_sources / len(df_main) * 100)
            
            # CPS URL citation
            if 'Kaysun_URL_Cited' not in df_main.columns:
                df_main['Kaysun_URL_Cited'] = df_main['Sources_Cited'].str.contains('kaysun.com', case=False, na=False)
            
            cps_url_citations = df_main['Kaysun_URL_Cited'].sum()
            cps_url_rate = (cps_url_citations / len(df_main) * 100)
            
            # Summary metrics
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Responses with Sources", f"{responses_with_sources}/{len(df_main)}")
            
            with col2:
                st.metric("Kaysun Website Citations", f"{cps_url_citations}")
            
            with col3:
                # Average sources per response
                source_counts = df_main['Sources_Cited'].apply(
                    lambda x: len(str(x).split(', ')) if x and str(x) != '' else 0
                )
                avg_sources = source_counts.mean()
                st.metric("Avg Sources per Response", f"{avg_sources:.1f}")
            
            with col4:
                # CPS URL citation when mentioned
                cps_mentioned_df = df_main[df_main['Kaysun_Mentioned']]
                if len(cps_mentioned_df) > 0:
                    url_when_mentioned = (cps_mentioned_df['Kaysun_URL_Cited'].sum() / len(cps_mentioned_df) * 100)
                    st.metric("URL When Mentioned", f"{url_when_mentioned:.1f}%")
                else:
                    st.metric("URL When Mentioned", "N/A")
            
            st.markdown("---")
            
            # Citation rate by LLM source
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### 📊 Citation Rate by LLM")
                citation_by_source = df_main.groupby('Source').apply(
                    lambda x: (x['Sources_Cited'].apply(lambda y: len(str(y)) > 0 and str(y) != '').sum() / len(x) * 100)
                ).round(1)
                
                fig = px.bar(x=citation_by_source.index, y=citation_by_source.values,
                           title='Percentage of Responses with Sources',
                           labels={'x': 'LLM Source', 'y': 'Citation Rate (%)'},
                           color=citation_by_source.values,
                           color_continuous_scale='Blues',
                           text=citation_by_source.values)
                fig.update_traces(textposition='outside')
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.markdown("#### 🌐 Kaysun Website Citation by LLM")
                cps_citation_by_source = df_main.groupby('Source').apply(
                    lambda x: (x['Kaysun_URL_Cited'].sum() / len(x) * 100)
                ).round(1)
                
                fig = px.bar(x=cps_citation_by_source.index, y=cps_citation_by_source.values,
                           title='Kaysun Website Citation Rate',
                           labels={'x': 'LLM Source', 'y': 'Citation Rate (%)'},
                           color=cps_citation_by_source.values,
                           color_continuous_scale='Greens',
                           text=cps_citation_by_source.values)
                fig.update_traces(textposition='outside')
                st.plotly_chart(fig, use_container_width=True)
            
            st.markdown("---")
            
            # Extract and analyze all URLs
            st.markdown("#### 🔝 Most Frequently Cited Domains")
            
            all_urls = []
            for sources in df_main['Sources_Cited']:
                if sources and str(sources) != '':
                    urls = str(sources).split(', ')
                    all_urls.extend(urls)
            
            if all_urls:
                # Extract domains from URLs
                import re
                from urllib.parse import urlparse
                
                domains = []
                for url in all_urls:
                    try:
                        parsed = urlparse(url)
                        domain = parsed.netloc.replace('www.', '')
                        if domain:
                            domains.append(domain)
                    except:
                        pass
                
                if domains:
                    domain_counts = pd.Series(domains).value_counts().head(15)
                    
                    # Highlight CPS domain
                    colors = ['#28a745' if 'kaysun.com' in domain else '#6c757d' for domain in domain_counts.index]
                    
                    fig = px.bar(x=domain_counts.values, y=domain_counts.index, orientation='h',
                               title='Top 15 Most Cited Domains',
                               labels={'x': 'Number of Citations', 'y': 'Domain'},
                               text=domain_counts.values)
                    fig.update_traces(marker_color=colors, textposition='outside')
                    fig.update_layout(showlegend=False, height=500)
                    st.plotly_chart(fig, use_container_width=True)
                    
                    st.caption("🟢 Green = Kaysun Website | ⚫ Gray = Other domains")
                    
                    # Show if CPS is in top domains
                    cps_rank = None
                    for rank, (domain, count) in enumerate(domain_counts.items(), 1):
                        if 'kaysun.com' in domain:
                            cps_rank = rank
                            break
                    
                    if cps_rank:
                        st.success(f"✅ Kaysun Website ranks **#{cps_rank}** among cited domains with **{domain_counts.iloc[cps_rank-1]} citations**")
                    else:
                        st.warning("⚠️ Kaysun Website does not appear in the top 15 cited domains")
                else:
                    st.info("No valid domains found in cited sources")
            else:
                st.info("No sources were cited in the responses")
            
            st.markdown("---")
            
            # Detailed source breakdown by query (for negative results)
            st.markdown("#### 🔍 Sources Cited in Negative Results")
            st.caption("What sources are LLMs citing when they DON'T mention Kaysun?")
            
            negative_with_sources = negative_results[negative_results['Sources_Cited'].apply(lambda x: len(str(x)) > 0 and str(x) != '')]
            
            if len(negative_with_sources) > 0:
                st.info(f"📊 {len(negative_with_sources)} out of {len(negative_results)} negative responses ({len(negative_with_sources)/len(negative_results)*100:.1f}%) included source citations")
                
                # Extract domains from negative results
                negative_urls = []
                for sources in negative_with_sources['Sources_Cited']:
                    if sources and str(sources) != '':
                        urls = str(sources).split(', ')
                        negative_urls.extend(urls)
                
                negative_domains = []
                for url in negative_urls:
                    try:
                        parsed = urlparse(url)
                        domain = parsed.netloc.replace('www.', '')
                        if domain:
                            negative_domains.append(domain)
                    except:
                        pass
                
                if negative_domains:
                    negative_domain_counts = pd.Series(negative_domains).value_counts().head(10)
                    
                    fig = px.bar(x=negative_domain_counts.values, y=negative_domain_counts.index, orientation='h',
                               title='Top 10 Domains Cited When Kaysun NOT Mentioned',
                               labels={'x': 'Number of Citations', 'y': 'Domain'},
                               color=negative_domain_counts.values,
                               color_continuous_scale='Reds',
                               text=negative_domain_counts.values)
                    fig.update_traces(textposition='outside')
                    fig.update_layout(height=400)
                    st.plotly_chart(fig, use_container_width=True)
                    
                    st.warning("💡 **Action Item**: These domains are competing for visibility. Consider creating comparison content or getting featured on these sites.")
            else:
                st.info("None of the negative results included source citations")
            
            st.markdown("---")
            
            # Detailed Query Breakdown - SHOW ALL 3 LLM RESPONSES
            st.markdown("### 🔍 Detailed Query-by-Query Breakdown")
            st.caption("Expandable view showing ALL LLM responses for each query (highlighting which didn't mention Kaysun)")
            
            unique_queries = negative_results['Query'].unique()
            
            for query_idx, query in enumerate(unique_queries, 1):
                # Get ALL responses for this query (not just negatives)
                query_data = df_main[df_main['Query'] == query]
                
                # Check if ANY LLM mentioned CPS for this query
                any_mentioned = query_data['Kaysun_Mentioned'].any()
                
                # Status indicator
                if any_mentioned:
                    status_color = "#ffc107"
                    status_icon = "🟡"
                    status_text = "Partial Coverage"
                else:
                    status_color = "#dc3545"
                    status_icon = "🔴"
                    status_text = "Complete Gap"
                
                with st.expander(f"{status_icon} Query {query_idx}: {query[:80]}{'...' if len(query) > 80 else ''}", expanded=False):
                    # Show full query
                    st.markdown(f"**Full Query:** {query}")
                    
                    # Status message
                    if any_mentioned:
                        mentioned_by = query_data[query_data['Kaysun_Mentioned']]['Source'].tolist()
                        not_mentioned_by = query_data[~query_data['Kaysun_Mentioned']]['Source'].tolist()
                        st.info(f"✅ **Kaysun mentioned by:** {', '.join(mentioned_by)}")
                        st.warning(f"❌ **Missing from:** {', '.join(not_mentioned_by)}")
                    else:
                        st.error("🔴 **CRITICAL**: Kaysun NOT mentioned by ANY LLM for this query!")
                    
                    st.markdown("---")
                    
                    # Show ALL 3 responses in columns
                    cols = st.columns(min(len(query_data), 3))
                    
                    for idx, (_, row) in enumerate(query_data.iterrows()):
                        col_idx = idx % 3
                        
                        with cols[col_idx]:
                            # Determine if CPS was mentioned in this response
                            cps_mentioned = row['Kaysun_Mentioned']
                            
                            # Header with color coding
                            if cps_mentioned:
                                header_color = "#28a745"  # Green
                                status_badge = "✅ Mentioned"
                            else:
                                header_color = "#dc3545"  # Red
                                status_badge = "❌ Not Mentioned"
                            
                            st.markdown(f"""
                            <div style="background: {header_color}; padding: 0.5rem; 
                                       border-radius: 5px; margin-bottom: 0.5rem;">
                                <strong style="color: white;">{row['Source']}</strong>
                                <span style="color: white; float: right;">{status_badge}</span>
                            </div>
                            """, unsafe_allow_html=True)
                            
                            # Response text - FULL RESPONSE
                            response_text = str(row['Response'])
                            
                            # Show full response in an expandable area
                            with st.expander("📄 View Full Response", expanded=False):
                                st.markdown(response_text)
                            
                            # Show preview (first 300 chars)
                            preview_text = response_text[:300] + "..." if len(response_text) > 300 else response_text
                            st.markdown(f"**Preview:** {preview_text}")
                            
                            # Show position if CPS was mentioned
                            if cps_mentioned and 'Kaysun_Position' in row:
                                st.success(f"📍 **Position:** {row['Kaysun_Position']}")
                                if 'Context_Type' in row:
                                    context = row['Context_Type']
                                    context_icon = "😊" if context == "Positive" else "😐" if context == "Neutral" else "😟"
                                    st.info(f"{context_icon} **Context:** {context}")
                            
                            # Show competitors if mentioned
                            if row['Competitors_Found'] and str(row['Competitors_Found']) != '':
                                st.warning(f"🏆 **Competitors:** {row['Competitors_Found']}")
                            else:
                                st.caption("No competitors mentioned")
                            
                            # Response time
                            st.caption(f"⏱️ Response time: {row['Response_Time']}s")
                            
                            st.markdown("---")
            
            # Simple download
            st.download_button(
                "📥 Download Negative Results (CSV)",
                negative_results.to_csv(index=False),
                "kaysun_queries_without_mentions.csv",
                "text/csv",
                help="Download all responses where Kaysun was not mentioned"
            )
        
        else:
            st.success("🎉 **Excellent!** Kaysun was mentioned in ALL query responses!")
        
        st.divider()
        
        # Download enhanced dataset
        st.subheader("📥 Download Enhanced Dataset")
        st.download_button(
            "Download Complete Analysis CSV",
            df_main.to_csv(index=False),
            "kaysun_visibility_analysis.csv",
            "text/csv"
        )

# ─── TAB 3: COMPETITOR COMPARISON ─────────────────────────────────────────────
# ─── TAB 3: COMPETITOR COMPARISON ─────────────────────────────────────────────
with tab3:
    st.markdown("### 🏆 Competitor Comparison")
    st.caption("Head-to-head analysis comparing Kaysun against key competitors")
    
    data_source = st.radio(
        "Choose data source:",
        ["Use results from Multi-LLM Generator", "Upload CSV file", "Run new queries"]
    )
    
    if data_source == "Use results from Multi-LLM Generator":
        if 'latest_results' in st.session_state:
            st.success("Using results from Multi-LLM Response Generator")
            df_comp = st.session_state.latest_results.copy()
            
            selected_competitors = st.multiselect(
                "Select Competitors to Analyze:",
                ["Kaysun"] + COMPETITORS,
                default=["Kaysun"] + COMPETITORS[:3]
            )
            
            if st.button("🔍 Analyze Competitors", key="analyze_existing"):
                competitor_analysis = {}
                
                for competitor in selected_competitors:
                    search_term = "kaysun" if competitor == "Kaysun" else competitor.lower()
                    mentions = df_comp['Response'].apply(
                        lambda x: search_term in str(x).lower() and not str(x).startswith("ERROR")
                    )
                    positions = df_comp['Response'].apply(lambda x: analyze_position(x, competitor))
                    contexts = df_comp['Response'].apply(lambda x: analyze_context(x, competitor))
                    
                    competitor_analysis[competitor] = {
                        'mention_rate': (mentions.sum() / len(df_comp) * 100),
                        'avg_position': sum([p[1] for p in positions if p[1] > 0]) / max(sum([1 for p in positions if p[1] > 0]), 1),
                        'positive_context': sum([1 for c in contexts if c[0] == 'Positive']) / len(df_comp) * 100,
                        'first_third_rate': sum([1 for p in positions if p[0] == 'First Third']) / len(df_comp) * 100
                    }
                
                st.subheader("🏆 Competitor Performance Matrix")
                
                comparison_df = pd.DataFrame(competitor_analysis).T.round(1)
                comparison_df.columns = ['Mention Rate (%)', 'Avg Position', 'Positive Context (%)', 'First Third (%)']
                
                # Add ranking column
                comparison_df['Overall Rank'] = comparison_df['Mention Rate (%)'].rank(ascending=False).astype(int)
                
                st.dataframe(
                    comparison_df.style.background_gradient(subset=['Mention Rate (%)'], cmap='RdYlGn')
                                      .background_gradient(subset=['Positive Context (%)'], cmap='RdYlGn')
                                      .background_gradient(subset=['First Third (%)'], cmap='RdYlGn')
                                      .background_gradient(subset=['Avg Position'], cmap='RdYlGn_r'),
                    use_container_width=True
                )
                
                # Show Kaysun's rank
                if 'Kaysun' in comparison_df.index:
                    kaysun_rank = comparison_df.loc['Kaysun', 'Overall Rank']
                    total_competitors = len(comparison_df)
                    
                    if kaysun_rank == 1:
                        st.success(f"🥇 **Kaysun ranks #1** out of {total_competitors} competitors!")
                    elif kaysun_rank <= 3:
                        st.info(f"🥈 **Kaysun ranks #{int(kaysun_rank)}** out of {total_competitors} competitors")
                    else:
                        st.warning(f"📊 **Kaysun ranks #{int(kaysun_rank)}** out of {total_competitors} competitors")
                
                st.divider()
                
                # NEW: Head-to-Head Comparison Radar Chart
                st.subheader("📊 Multi-Dimensional Comparison")
                st.caption("Radar chart showing performance across all metrics")
                
                # Create radar chart
                categories = ['Mention Rate', 'First Third Rate', 'Positive Context']
                
                fig = go.Figure()
                
                for competitor in selected_competitors:
                    if competitor in competitor_analysis:
                        values = [
                            competitor_analysis[competitor]['mention_rate'],
                            competitor_analysis[competitor]['first_third_rate'],
                            competitor_analysis[competitor]['positive_context']
                        ]
                        
                        fig.add_trace(go.Scatterpolar(
                            r=values,
                            theta=categories,
                            fill='toself',
                            name=competitor
                        ))
                
                fig.update_layout(
                    polar=dict(
                        radialaxis=dict(
                            visible=True,
                            range=[0, 100]
                        )),
                    showlegend=True,
                    title="Competitive Performance Radar"
                )
                
                st.plotly_chart(fig, use_container_width=True)
                
                st.divider()
                
                # NEW: Win/Loss Analysis
                st.subheader("⚔️ Win/Loss Analysis")
                st.caption("Query-by-query breakdown: Where Kaysun wins vs loses to competitors")
                
                # Analyze each query
                win_loss_data = []
                
                for query in df_comp['Query'].unique():
                    query_data = df_comp[df_comp['Query'] == query]
                    
                    # Check who appears in this query
                    kaysun_appears = any(query_data['Response'].apply(
                        lambda x: 'kaysun' in str(x).lower() and not str(x).startswith("ERROR")
                    ))
                    
                    competitors_appear = []
                    for comp in selected_competitors:
                        if comp != "Kaysun":
                            comp_appears = any(query_data['Response'].apply(
                                lambda x: comp.lower() in str(x).lower() and not str(x).startswith("ERROR")
                            ))
                            if comp_appears:
                                competitors_appear.append(comp)
                    
                    # Classify outcome
                    if kaysun_appears and not competitors_appear:
                        outcome = "🟢 Win (Kaysun Only)"
                    elif kaysun_appears and competitors_appear:
                        outcome = "🟡 Tie (Both Appear)"
                    elif not kaysun_appears and competitors_appear:
                        outcome = "🔴 Loss (Competitor Only)"
                    else:
                        outcome = "⚪ Neither"
                    
                    win_loss_data.append({
                        'Query': query,
                        'Outcome': outcome,
                        'Competitors Present': ', '.join(competitors_appear) if competitors_appear else 'None'
                    })
                
                win_loss_df = pd.DataFrame(win_loss_data)
                
                # Summary counts
                col1, col2, col3, col4 = st.columns(4)
                
                wins = (win_loss_df['Outcome'] == '🟢 Win (Kaysun Only)').sum()
                ties = (win_loss_df['Outcome'] == '🟡 Tie (Both Appear)').sum()
                losses = (win_loss_df['Outcome'] == '🔴 Loss (Competitor Only)').sum()
                neither = (win_loss_df['Outcome'] == '⚪ Neither').sum()
                
                with col1:
                    st.metric("🟢 Wins", wins)
                
                with col2:
                    st.metric("🟡 Ties", ties)
                
                with col3:
                    st.metric("🔴 Losses", losses)
                
                with col4:
                    st.metric("⚪ Neither", neither)
                
                # Show win/loss breakdown
                st.dataframe(win_loss_df, use_container_width=True, height=300)
                
                st.divider()
                
                # NEW: Co-occurrence Matrix
                st.subheader("🔗 Co-Mention Analysis")
                st.caption("How often competitors appear together with Kaysun in the same responses")
                
                co_mention_matrix = []
                
                for comp in selected_competitors:
                    if comp == "Kaysun":
                        continue
                    
                    # Count queries where both Kaysun and this competitor appear
                    both_count = 0
                    kaysun_only = 0
                    comp_only = 0
                    
                    for query in df_comp['Query'].unique():
                        query_data = df_comp[df_comp['Query'] == query]
                        
                        kaysun_in_query = any(query_data['Response'].apply(
                            lambda x: 'kaysun' in str(x).lower() and not str(x).startswith("ERROR")
                        ))
                        
                        comp_in_query = any(query_data['Response'].apply(
                            lambda x: comp.lower() in str(x).lower() and not str(x).startswith("ERROR")
                        ))
                        
                        if kaysun_in_query and comp_in_query:
                            both_count += 1
                        elif kaysun_in_query:
                            kaysun_only += 1
                        elif comp_in_query:
                            comp_only += 1
                    
                    co_mention_matrix.append({
                        'Competitor': comp,
                        'Both Mentioned': both_count,
                        'Kaysun Only': kaysun_only,
                        'Competitor Only': comp_only,
                        'Co-Mention Rate (%)': round(both_count / max(both_count + kaysun_only + comp_only, 1) * 100, 1)
                    })
                
                co_mention_df = pd.DataFrame(co_mention_matrix)
                
                if len(co_mention_df) > 0:
                    st.dataframe(co_mention_df, use_container_width=True)
                    
                    # Visualize co-mention rates
                    fig = px.bar(co_mention_df, x='Competitor', y='Co-Mention Rate (%)',
                               title='How Often Competitors Appear WITH Kaysun',
                               color='Co-Mention Rate (%)',
                               color_continuous_scale='Bluered',
                               text='Co-Mention Rate (%)')
                    fig.update_traces(textposition='outside')
                    st.plotly_chart(fig, use_container_width=True)
                    
                    st.info("💡 **High co-mention rate** = Often compared together (direct competitors)\n\n**Low co-mention rate** = Appear in different contexts (different market positioning)")
                
                st.divider()
                
                # NEW: Competitive Strengths & Weaknesses
                st.subheader("💪 Competitive Strengths & Weaknesses")
                st.caption("Where Kaysun outperforms vs underperforms against selected competitors")
                
                if 'Kaysun' in comparison_df.index:
                    kaysun_metrics = comparison_df.loc['Kaysun']
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("#### ✅ Strengths")
                        strengths = []
                        
                        # Check each metric
                        for metric in ['Mention Rate (%)', 'First Third (%)', 'Positive Context (%)']:
                            kaysun_value = kaysun_metrics[metric]
                            competitor_values = [comparison_df.loc[comp, metric] for comp in selected_competitors if comp != 'Kaysun']
                            
                            if competitor_values:
                                avg_competitor = sum(competitor_values) / len(competitor_values)
                                
                                if kaysun_value > avg_competitor:
                                    diff = kaysun_value - avg_competitor
                                    strengths.append(f"**{metric}**: {kaysun_value:.1f}% (↑ {diff:.1f}% above avg)")
                        
                        if strengths:
                            for strength in strengths:
                                st.success(strength)
                        else:
                            st.info("No clear strengths identified")
                    
                    with col2:
                        st.markdown("#### ⚠️ Weaknesses")
                        weaknesses = []
                        
                        # Check each metric
                        for metric in ['Mention Rate (%)', 'First Third (%)', 'Positive Context (%)']:
                            kaysun_value = kaysun_metrics[metric]
                            competitor_values = [comparison_df.loc[comp, metric] for comp in selected_competitors if comp != 'Kaysun']
                            
                            if competitor_values:
                                avg_competitor = sum(competitor_values) / len(competitor_values)
                                
                                if kaysun_value < avg_competitor:
                                    diff = avg_competitor - kaysun_value
                                    weaknesses.append(f"**{metric}**: {kaysun_value:.1f}% (↓ {diff:.1f}% below avg)")
                        
                        if weaknesses:
                            for weakness in weaknesses:
                                st.warning(weakness)
                        else:
                            st.success("No clear weaknesses identified")
                
                st.divider()
                
                # Original charts with better titles
                st.subheader("📈 Performance Comparison Charts")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    mention_rates = [competitor_analysis[comp]['mention_rate'] for comp in selected_competitors]
                    fig = px.bar(x=selected_competitors, y=mention_rates,
                                title="Overall Mention Rate Comparison",
                                labels={'x': 'Company', 'y': 'Mention Rate (%)'},
                                color=mention_rates,
                                color_continuous_scale='RdYlGn',
                                text=mention_rates)
                    fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    first_third_rates = [competitor_analysis[comp]['first_third_rate'] for comp in selected_competitors]
                    fig = px.bar(x=selected_competitors, y=first_third_rates,
                                title="Early Position Rate (First Third)",
                                labels={'x': 'Company', 'y': 'First Third Rate (%)'},
                                color=first_third_rates,
                                color_continuous_scale='RdYlGn',
                                text=first_third_rates)
                    fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    st.plotly_chart(fig, use_container_width=True)
                
                # Download comparison data
                st.download_button(
                    "📥 Download Competitor Analysis (CSV)",
                    comparison_df.to_csv(),
                    "kaysun_competitor_comparison.csv",
                    "text/csv"
                )
        else:
            st.warning("No results available. Please run queries in Tab 1 first.")
    
    elif data_source == "Upload CSV file":
        uploaded_comp = st.file_uploader("Upload CSV", type="csv", key="comp_upload")
        if uploaded_comp:
            df_comp = pd.read_csv(uploaded_comp)
            st.success("File uploaded! Configure competitors above and click 'Analyze Competitors'")
    
    else:
        use_predefined = st.checkbox("Use predefined 20 queries", value=True)
        
        if use_predefined:
            st.text_area("Queries to run:", value="\n".join([q.split("--")[0].strip() for q in PREDEFINED_QUERIES]), height=200, disabled=True)
        else:
            comparison_queries = st.text_area(
                "Comparison Queries (one per line):",
                height=150,
                placeholder="Compare B2B marketing agencies\nBest HubSpot partners"
            )
        
        if st.button("🔍 Run Competitor Analysis", key="competitor_analysis"):
            queries = PREDEFINED_QUERIES if use_predefined else [q.strip() for q in comparison_queries.splitlines() if q.strip()]
            
            if queries:
                with st.spinner("Running competitor analysis..."):
                    results = process_queries_parallel(queries)
                    df_comp = pd.DataFrame(results)
                    st.session_state.latest_results = df_comp
                    st.success("✅ Analysis complete! Select competitors above and click 'Analyze Competitors'")
                    st.rerun()


# ─── TAB 4: GAP ANALYSIS & OPPORTUNITIES ─────────────────────────────────────
# ─── TAB 4: GAP ANALYSIS & OPPORTUNITIES ─────────────────────────────────────
with tab4:
    st.markdown("### 🎯 Gap Analysis & Strategic Opportunities")
    st.caption("Understand where Kaysun is missing and develop targeted content strategies to close visibility gaps")
    
    gap_file = st.file_uploader("Upload results CSV", type="csv", key="gap_upload_tab4")
    
    df_gap = None
    
    if 'latest_results' in st.session_state and st.session_state.latest_results is not None:
        use_latest_gap = st.checkbox("Use results from Multi-LLM Generator", value=True, key="gap_use_latest_tab4")
        if use_latest_gap:
            df_gap = st.session_state.latest_results.copy()
    
    if df_gap is None and gap_file is not None:
        df_gap = pd.read_csv(gap_file)
    
    if df_gap is not None:
        # Ensure necessary columns
        if 'Kaysun_Mentioned' not in df_gap.columns:
            df_gap['Kaysun_Mentioned'] = df_gap['Response'].apply(
                lambda x: ('kaysun' in str(x).lower()) and not str(x).startswith("ERROR")
            )
        
        if 'Competitors_Found' not in df_gap.columns:
            competitor_analysis = df_gap['Response'].apply(extract_competitors_detailed)
            df_gap['Competitors_Found'] = [', '.join(c[0]) if c[0] else '' for c in competitor_analysis]
        
        df_gap['Has_Competitors'] = df_gap['Competitors_Found'].apply(lambda x: len(str(x)) > 0 and str(x) != '')
        
        # Calculate categories
        cps_only = df_gap[df_gap['Kaysun_Mentioned'] & ~df_gap['Has_Competitors']]
        competitors_only = df_gap[~df_gap['Kaysun_Mentioned'] & df_gap['Has_Competitors']]
        both_mentioned = df_gap[df_gap['Kaysun_Mentioned'] & df_gap['Has_Competitors']]
        neither_mentioned = df_gap[~df_gap['Kaysun_Mentioned'] & ~df_gap['Has_Competitors']]
        
        # SECTION 1: EXECUTIVE SUMMARY WITH CLICKABLE CARDS
        st.markdown("## 📊 Executive Summary")
        st.markdown("**What this tells you:** High-level overview of where CPS stands in LLM responses")
        st.caption("These four categories help you quickly understand your visibility landscape and identify immediate priorities. **Click on any card to see detailed queries.**")
        
        # Initialize session state for selected category
        if 'selected_category' not in st.session_state:
            st.session_state.selected_category = None
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            if st.button(f"✅ Exclusive Wins\n\n{len(cps_only)}\n\nKaysun only, no competitors", 
                        key="btn_exclusive", use_container_width=True):
                st.session_state.selected_category = 'exclusive'
            st.caption("**Good:** You own these conversations")
        
        with col2:
            if st.button(f"🚨 Critical Gaps\n\n{len(competitors_only)}\n\nCompetitors appear, you don't", 
                        key="btn_critical", use_container_width=True):
                st.session_state.selected_category = 'critical'
            st.caption("**Action needed:** Create content here")
        
        with col3:
            if st.button(f"⚔️ Competitive Arena\n\n{len(both_mentioned)}\n\nYou and competitors both appear", 
                        key="btn_competitive", use_container_width=True):
                st.session_state.selected_category = 'competitive'
            st.caption("**Optimize:** Improve your positioning")
        
        with col4:
            if st.button(f"💡 Blue Ocean\n\n{len(neither_mentioned)}\n\nGeneric responses, no brands", 
                        key="btn_blue_ocean", use_container_width=True):
                st.session_state.selected_category = 'blue_ocean'
            st.caption("**Opportunity:** Be first to claim space")
        
        # Display detailed queries based on selected category
        if st.session_state.selected_category is not None:
            st.divider()
            
            # Determine which dataset to show
            if st.session_state.selected_category == 'exclusive':
                selected_df = cps_only
                category_title = "✅ Exclusive Wins - Detailed View"
                category_desc = "Queries where Kaysun appears and no competitors are mentioned"
                category_color = "#28a745"
            elif st.session_state.selected_category == 'critical':
                selected_df = competitors_only
                category_title = "🚨 Critical Gaps - Detailed View"
                category_desc = "Queries where competitors appear but CPS doesn't"
                category_color = "#dc3545"
            elif st.session_state.selected_category == 'competitive':
                selected_df = both_mentioned
                category_title = "⚔️ Competitive Arena - Detailed View"
                category_desc = "Queries where both CPS and competitors appear"
                category_color = "#ffc107"
            else:  # blue_ocean
                selected_df = neither_mentioned
                category_title = "💡 Blue Ocean - Detailed View"
                category_desc = "Queries with generic responses, no brands mentioned"
                category_color = "#6c757d"
            
            st.markdown(f"## {category_title}")
            st.markdown(f"**{category_desc}**")
            
            # Clear selection button
            if st.button("← Back to Summary", key="back_to_summary"):
                st.session_state.selected_category = None
                st.rerun()
            
            if len(selected_df) > 0:
                # Get unique queries
                unique_queries = selected_df['Query'].unique()
                
                st.markdown(f"**Total queries in this category:** {len(unique_queries)}")
                st.caption("Each query shows responses from all three LLMs side-by-side")
                
                # Show all queries in this category
                for idx, query in enumerate(unique_queries, 1):
                    query_responses = df_gap[df_gap['Query'] == query]
                    
                    with st.expander(f"Query #{idx}: {query[:100]}{'...' if len(query) > 100 else ''}", 
                                    expanded=(idx == 1)):
                        st.markdown(f"**Full Query:** {query}")
                        
                        # Show category-specific insights
                        cps_in_query = query_responses['Kaysun_Mentioned'].any()
                        competitors_in_query = query_responses['Has_Competitors'].any()
                        
                        if cps_in_query and competitors_in_query:
                            st.info("🤝 **Status:** Competitive landscape - Both Kaysun and competitors present")
                        elif cps_in_query:
                            st.success("✅ **Status:** Kaysun dominates - No competitors mentioned")
                        elif competitors_in_query:
                            st.error("⚠️ **Status:** Critical gap - Competitors present, Kaysun missing")
                        else:
                            st.warning("💡 **Status:** Opportunity - Generic responses, be first to claim")
                        
                        # Show which LLMs mention CPS vs competitors
                        cps_sources = query_responses[query_responses['Kaysun_Mentioned']]['Source'].tolist()
                        competitor_sources = query_responses[query_responses['Has_Competitors']]['Source'].tolist()
                        
                        if cps_sources:
                            st.success(f"✅ **Kaysun mentioned by:** {', '.join(cps_sources)}")
                        if competitor_sources:
                            st.warning(f"🏆 **Competitors mentioned by:** {', '.join(competitor_sources)}")
                        
                        st.markdown("---")
                        st.markdown("### 🔍 Side-by-Side LLM Responses")
                        
                        # Show all 3 responses side by side
                        cols = st.columns(3)
                        
                        for col_idx, (_, row) in enumerate(query_responses.iterrows()):
                            with cols[col_idx]:
                                has_cps = row['Kaysun_Mentioned']
                                has_competitors = row['Has_Competitors']
                                
                                # Determine status and color
                                if has_cps and has_competitors:
                                    status = "🤝 Competitive"
                                    header_color = "#ffc107"
                                elif has_cps:
                                    status = "✅ Kaysun Only"
                                    header_color = "#28a745"
                                elif has_competitors:
                                    status = "🚨 Gap"
                                    header_color = "#dc3545"
                                else:
                                    status = "💡 Generic"
                                    header_color = "#6c757d"
                                
                                st.markdown(f"""
                                <div style="background: {header_color}; padding: 0.5rem; border-radius: 5px; margin-bottom: 0.5rem;">
                                    <strong style="color: white;">{row['Source']}</strong><br/>
                                    <span style="color: white; font-size: 0.85rem;">{status}</span>
                                </div>
                                """, unsafe_allow_html=True)
                                
                                # Response preview (snippet)
                                response = str(row['Response'])
                                snippet = response[:200] + "..." if len(response) > 200 else response
                                
                                st.markdown("**Snippet:**")
                                st.markdown(f"<div style='font-size: 0.85rem; color: #555;'>{snippet}</div>", 
                                           unsafe_allow_html=True)
                                
                                # Show full response option
                                with st.expander("📄 View Full Response"):
                                    st.markdown(response)
                                
                                # Show competitors if present
                                if has_competitors:
                                    comps = row['Competitors_Found']
                                    st.warning(f"**Competitors:** {comps}")
                                
                                # Show if Kaysun mentioned
                                if has_cps:
                                    st.success("✓ Kaysun mentioned")
                                
                                st.markdown("---")
                        
                        # Category-specific recommendations
                        st.markdown("### 💡 Recommendation")
                        
                        if st.session_state.selected_category == 'critical':
                            # Extract competitors for recommendation
                            query_comps = []
                            for comp_str in query_responses[query_responses['Has_Competitors']]['Competitors_Found']:
                                if comp_str and str(comp_str) != '':
                                    query_comps.extend(str(comp_str).split(', '))
                            
                            if query_comps:
                                top_comp = max(set(query_comps), key=query_comps.count)
                                st.error(f"🚨 **Priority Action:** Create content addressing this query. Consider comparison content with {top_comp} or comprehensive guides on this topic.")
                            else:
                                st.error("🚨 **Priority Action:** Create authoritative content on this topic.")
                        
                        elif st.session_state.selected_category == 'exclusive':
                            st.success("✅ **Maintain:** Continue producing quality content on this topic. Consider expanding or updating existing content to maintain dominance.")
                        
                        elif st.session_state.selected_category == 'competitive':
                            st.info("⚔️ **Optimize:** Enhance your content to improve positioning. Consider adding more depth, case studies, or unique insights to stand out from competitors.")
                        
                        else:  # blue_ocean
                            st.info("💡 **Opportunity:** Create first-mover content to establish CPS as the authority on this topic before competitors enter the space.")
            
            else:
                st.info(f"No queries found in this category.")
            
            st.divider()
        
        # SECTION 2: WHERE ARE THE GAPS?
        if len(competitors_only) > 0:
            st.markdown("## 🚨 Critical Gap Analysis")
            st.markdown("**What this tells you:** Which LLM platforms have the most visibility gaps for CPS")
            st.caption("Understanding which AI platform is not recommending you helps prioritize optimization efforts. If one LLM consistently excludes you, focus your content optimization for that platform's algorithms.")
            
            col1, col2 = st.columns(2)
            
            with col1:
                gap_by_source = competitors_only.groupby('Source').size().sort_values(ascending=False)
                
                fig = px.bar(
                    x=gap_by_source.index,
                    y=gap_by_source.values,
                    title="Number of Gaps by LLM Platform",
                    labels={'x': 'LLM Platform', 'y': 'Number of Gap Responses'},
                    color=gap_by_source.values,
                    color_continuous_scale='Reds',
                    text=gap_by_source.values
                )
                fig.update_traces(textposition='outside')
                st.plotly_chart(fig, use_container_width=True)
                
                worst_llm = gap_by_source.idxmax()
                st.warning(f"⚠️ **{worst_llm}** has the most gaps ({gap_by_source[worst_llm]} responses)")
            
            with col2:
                total_by_source = df_gap.groupby('Source').size()
                gap_pct_by_source = (gap_by_source / total_by_source * 100).round(1)
                
                fig = px.bar(
                    x=gap_pct_by_source.index,
                    y=gap_pct_by_source.values,
                    title="Gap Rate by LLM Platform (%)",
                    labels={'x': 'LLM Platform', 'y': 'Gap Rate (%)'},
                    color=gap_pct_by_source.values,
                    color_continuous_scale='Reds',
                    text=gap_pct_by_source.values
                )
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                st.plotly_chart(fig, use_container_width=True)
                
                st.info(f"💡 **Strategy:** Focus content optimization efforts on {worst_llm} to reduce gap rate from {gap_pct_by_source[worst_llm]:.1f}%")
            
            st.divider()
            
            # SECTION 3: WHO'S WINNING IN YOUR GAPS?
            st.markdown("## 🏆 Competitor Analysis in Gaps")
            st.markdown("**What this tells you:** Which competitors are capturing visibility where you're missing")
            st.caption("These are the brands LLMs recommend instead of CPS. Understanding who dominates your gaps helps you identify your main competitors and create competitive positioning content.")
            
            all_gap_competitors = []
            for comp_str in competitors_only['Competitors_Found']:
                if comp_str and str(comp_str) != '':
                    all_gap_competitors.extend(str(comp_str).split(', '))
            
            if all_gap_competitors:
                comp_counts = pd.Series(all_gap_competitors).value_counts().head(10)
                
                fig = px.bar(
                    x=comp_counts.values,
                    y=comp_counts.index,
                    orientation='h',
                    title="Top 10 Competitors Appearing in Your Gaps",
                    labels={'x': 'Number of Mentions', 'y': 'Competitor'},
                    color=comp_counts.values,
                    color_continuous_scale='Oranges',
                    text=comp_counts.values
                )
                fig.update_traces(textposition='outside')
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
                
                top_competitor = comp_counts.index[0]
                top_count = comp_counts.values[0]
                
                st.warning(f"🎯 **Primary Threat:** {top_competitor} appears in {top_count} of your gaps - they are your #1 competitor for these queries")
                st.info(f"💡 **Strategy:** Create comparison content (\"Kaysun vs {top_competitor}\") and ensure your content addresses the same topics they're being cited for")
            
            st.divider()
            
            # SECTION 4: GAP PRIORITIZATION MATRIX
            st.markdown("## 🎯 Gap Prioritization Matrix")
            st.caption("Prioritize which gaps to address first based on competitive intensity and query volume")
            
            # Analyze each gap query
            gap_priority_data = []
            
            for query in competitors_only['Query'].unique():
                query_gaps = competitors_only[competitors_only['Query'] == query]
                
                # Count unique competitors
                all_comps = []
                for comp_str in query_gaps['Competitors_Found']:
                    if comp_str and str(comp_str) != '':
                        all_comps.extend(str(comp_str).split(', '))
                unique_comps = len(set(all_comps))
                
                # Count how many LLMs have this gap
                llm_count = len(query_gaps)
                
                # Calculate priority score (higher = more urgent)
                priority_score = (unique_comps * 10) + (llm_count * 5)
                
                # Determine priority level
                if priority_score >= 25:
                    priority = "🔴 Critical"
                elif priority_score >= 15:
                    priority = "🟠 High"
                else:
                    priority = "🟡 Medium"
                
                gap_priority_data.append({
                    'Query': query[:80] + ('...' if len(query) > 80 else ''),
                    'Full_Query': query,
                    'Priority': priority,
                    'Score': priority_score,
                    'Competitors': unique_comps,
                    'LLMs Affected': llm_count,
                    'Top Competitor': max(set(all_comps), key=all_comps.count) if all_comps else 'None'
                })
            
            priority_df = pd.DataFrame(gap_priority_data).sort_values('Score', ascending=False)
            
            # Show top 10 priority gaps
            st.markdown("#### 🔝 Top 10 Priority Gaps to Address")
            
            st.dataframe(
                priority_df.head(10)[['Query', 'Priority', 'Competitors', 'LLMs Affected', 'Top Competitor']],
                use_container_width=True,
                height=400
            )
            
            st.caption("**Priority Score** = (Unique Competitors × 10) + (LLMs Affected × 5)")
            
            st.divider()
            
            # SECTION 5: GAP PATTERNS ANALYSIS
            st.markdown("## 🔍 Gap Pattern Analysis")
            st.caption("Identify common patterns in gaps to guide content strategy")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### 📊 Gaps by Query Type")
                
                gap_queries = competitors_only['Query'].unique()
                
                query_categories = {
                    'Industry-Specific': 0,
                    'Service-Based': 0,
                    'Comparison': 0,
                    'Problem/Solution': 0,
                    'General Discovery': 0
                }
                
                for query in gap_queries:
                    query_lower = query.lower()
                    if any(word in query_lower for word in ['manufacturing', 'industrial', 'engineering', 'logistics']):
                        query_categories['Industry-Specific'] += 1
                    elif any(word in query_lower for word in ['vs', 'compare', 'versus', 'alternative']):
                        query_categories['Comparison'] += 1
                    elif any(word in query_lower for word in ['how to', 'improve', 'generate', 'measure']):
                        query_categories['Problem/Solution'] += 1
                    elif any(word in query_lower for word in ['hubspot', 'implementation', 'consulting', 'marketing automation']):
                        query_categories['Service-Based'] += 1
                    else:
                        query_categories['General Discovery'] += 1
                
                fig = px.pie(
                    values=list(query_categories.values()),
                    names=list(query_categories.keys()),
                    title="Gap Distribution by Query Category"
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Show which category needs most attention
                top_category = max(query_categories, key=query_categories.get)
                st.info(f"💡 **Focus Area**: {top_category} queries need the most attention ({query_categories[top_category]} gaps)")
            
            with col2:
                st.markdown("#### 🌊 Gap Trends by LLM")
                
                # Already calculated above, reuse the variables
                fig = px.bar(
                    x=gap_pct_by_source.index,
                    y=gap_pct_by_source.values,
                    title="Gap Rate by LLM Platform",
                    labels={'x': 'LLM', 'y': 'Gap Rate (%)'},
                    color=gap_pct_by_source.values,
                    color_continuous_scale='Reds',
                    text=gap_pct_by_source.values
                )
                fig.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                st.plotly_chart(fig, use_container_width=True)
                
                st.warning(f"⚠️ **Action Needed**: {worst_llm} has the highest gap rate at {gap_pct_by_source[worst_llm]:.1f}%")
        
        else:
            st.success("## 🎉 Excellent Performance!")
            st.markdown("**No critical gaps found.** Kaysun appears in all queries where competitors are mentioned.")
            st.info("Continue monitoring and maintain your strong visibility across all LLM platforms.")
        
        st.divider()
        
        # SECTION 6: EXPORT & NEXT STEPS
        st.markdown("## 📥 Export & Take Action")
        st.markdown("**What to do next:** Download these analyses and use them to guide your content strategy")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Full export
            export_data = df_gap.copy()
            export_data['Gap_Category'] = 'Neither'
            export_data.loc[export_data['Kaysun_Mentioned'] & ~export_data['Has_Competitors'], 'Gap_Category'] = 'Exclusive Win'
            export_data.loc[~export_data['Kaysun_Mentioned'] & export_data['Has_Competitors'], 'Gap_Category'] = 'Critical Gap'
            export_data.loc[export_data['Kaysun_Mentioned'] & export_data['Has_Competitors'], 'Gap_Category'] = 'Competitive'
            
            st.download_button(
                "📥 Download Complete Gap Analysis",
                export_data.to_csv(index=False),
                "kaysun_complete_gap_analysis.csv",
                "text/csv",
                help="All responses categorized by gap type"
            )
        
        with col2:
            # Critical gaps only
            if len(competitors_only) > 0:
                critical_export = competitors_only.copy()
                
                st.download_button(
                    "📥 Download Critical Gaps Only",
                    critical_export.to_csv(index=False),
                    "kaysun_critical_gaps.csv",
                    "text/csv",
                    help="Only queries where competitors appear but CPS doesn't"
                )
        
        # Next steps guidance
        st.markdown("### 🎯 Recommended Next Steps")
        
        if len(competitors_only) > 0:
            top_comp_for_action = all_gap_competitors[0] if all_gap_competitors else 'top competitors'
            st.markdown(f"""
            <div style="background: #f8f9fa; padding: 1.5rem; border-radius: 8px; border-left: 4px solid #007bff;">
                <h4 style="margin-top: 0;">Your Action Plan:</h4>
                <ol style="line-height: 2;">
                    <li><strong>Immediate:</strong> Click on "Critical Gaps" above to see detailed queries and create content for the top 5</li>
                    <li><strong>This Month:</strong> Develop comparison content with {top_comp_for_action}</li>
                    <li><strong>Ongoing:</strong> Monitor "Competitive Arena" queries to improve positioning</li>
                    <li><strong>Strategic:</strong> Claim "Blue Ocean" opportunities before competitors</li>
                    <li><strong>Monitor:</strong> Re-run this analysis monthly to track improvement</li>
                </ol>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="background: #d4edda; padding: 1.5rem; border-radius: 8px; border-left: 4px solid #28a745;">
                <h4 style="margin-top: 0; color: #155724;">Maintain Your Lead:</h4>
                <ul style="line-height: 2; color: #155724;">
                    <li>Continue creating high-quality content on your established topics</li>
                    <li>Monitor competitor activity in your strong areas</li>
                    <li>Expand into adjacent topics to capture more "Blue Ocean" opportunities</li>
                </ul>
            </div>
            """, unsafe_allow_html=True)
    
    else:
        st.info("Please run queries in Tab 1 or upload a CSV file to perform gap analysis.")

# ─── TAB 5: TIME-SERIES DASHBOARD ───────────────────────────────────────────
with tab5:
    st.markdown("### 📊 Time-Series Dashboard")
    st.caption("Track CPS's search visibility performance over time")
    
    # Input section for Google Sheet URL
    st.markdown("#### 📥 Data Source")
    
    dashboard_sheet_url = st.text_input(
        "Google Sheet URL",
        placeholder="https://docs.google.com/spreadsheets/d/...",
        help="Paste the URL of the Google Sheet where your historical data is stored",
        key="dashboard_sheet_url"
    )
    st.caption("**Kaysun Master Sheet:** `https://docs.google.com/spreadsheets/d/1ioVoIt7Z-RW3ZZqWHmOsfolA9POpx8Iim-b00n0O__o/edit?usp=sharing`")
    
    col1, col2 = st.columns([1, 4])
    
    with col1:
        load_data_btn = st.button("📊 Load Data", type="primary")
    
    with col2:
        if dashboard_sheet_url:
            st.caption(f"Sheet configured: {dashboard_sheet_url[:50]}...")
    
    # Load and display data
    if load_data_btn or ('dashboard_data' in st.session_state and st.session_state.get('dashboard_sheet_url_cached') == dashboard_sheet_url):
        if not dashboard_sheet_url:
            st.warning("⚠️ Please enter a Google Sheet URL")
        else:
            with st.spinner("Loading data from Google Sheets..."):
                success, df_dashboard, message = load_data_from_google_sheets(dashboard_sheet_url)
                
                if success:
                    # Cache the data
                    st.session_state.dashboard_data = df_dashboard
                    st.session_state.dashboard_sheet_url_cached = dashboard_sheet_url
                    
                    st.success(f"✅ {message} - Loaded {len(df_dashboard)} rows")
                else:
                    st.error(f"❌ Failed to load data:")
                    st.code(message, language="text")
                    st.stop()
    
    # Display dashboard if data is loaded
    if 'dashboard_data' in st.session_state:
        df_dash = st.session_state.dashboard_data.copy()
        
        # Validate required columns
        if 'Upload_Date' not in df_dash.columns:
            st.error("❌ This sheet doesn't have an 'Upload_Date' column. Please use data from the updated upload function.")
            st.stop()
        
        # Remove rows with invalid dates
        df_dash = df_dash[df_dash['Upload_Date'].notna()]
        
        if len(df_dash) == 0:
            st.warning("⚠️ No valid data found with Upload_Date")
            st.stop()
        
        # Date range filter
        st.markdown("---")
        st.markdown("#### 🗓️ Date Range Filter")
        
        col1, col2 = st.columns(2)
        
        min_date = df_dash['Upload_Date'].min().date()
        max_date = df_dash['Upload_Date'].max().date()
        
        with col1:
            start_date = st.date_input("Start Date", min_date, min_value=min_date, max_value=max_date)
        
        with col2:
            end_date = st.date_input("End Date", max_date, min_value=min_date, max_value=max_date)
        
        # Filter data by date range
        df_dash = df_dash[
            (df_dash['Upload_Date'].dt.date >= start_date) & 
            (df_dash['Upload_Date'].dt.date <= end_date)
        ]
        
        if len(df_dash) == 0:
            st.warning("⚠️ No data in selected date range")
            st.stop()
        
        st.markdown("---")
        
        # Summary metrics
        st.markdown("## 📈 Overall Performance Summary")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            total_uploads = df_dash['Upload_Date'].nunique()
            st.metric("Total Upload Sessions", f"{total_uploads}")
        
        with col2:
            total_queries = len(df_dash)
            st.metric("Total Responses", f"{total_queries}")
        
        with col3:
            date_range_days = (end_date - start_date).days + 1
            st.metric("Date Range", f"{date_range_days} days")
        
        with col4:
            if 'Kaysun_Mentioned' in df_dash.columns:
                overall_mention_rate = (df_dash['Kaysun_Mentioned'].sum() / len(df_dash) * 100)
                st.metric("Overall Mention Rate", f"{overall_mention_rate:.1f}%")
        
        st.markdown("---")
        
        # Group data by upload date for time series
        df_dash['Upload_Date_Only'] = df_dash['Upload_Date'].dt.date
        
        # Calculate metrics by date
        metrics_by_date = df_dash.groupby('Upload_Date_Only').agg({
            'Kaysun_Mentioned': lambda x: (x.sum() / len(x) * 100) if 'Kaysun_Mentioned' in df_dash.columns else 0,
            'Response_Time': 'mean',
            'Query': 'count'
        }).reset_index()
        
        metrics_by_date.columns = ['Date', 'Mention_Rate', 'Avg_Response_Time', 'Response_Count']
        
        # Calculate additional metrics by date
        if 'Kaysun_Position' in df_dash.columns:
            first_third_by_date = df_dash.groupby('Upload_Date_Only').apply(
                lambda x: (x['Kaysun_Position'] == 'First Third').sum() / len(x) * 100
            ).reset_index(name='First_Third_Rate')
            first_third_by_date.columns = ['Date', 'First_Third_Rate']
            metrics_by_date = metrics_by_date.merge(first_third_by_date, on='Date', how='left')
        
        if 'Context_Type' in df_dash.columns:
            positive_by_date = df_dash.groupby('Upload_Date_Only').apply(
                lambda x: (x['Context_Type'] == 'Positive').sum() / len(x) * 100
            ).reset_index(name='Positive_Rate')
            positive_by_date.columns = ['Date', 'Positive_Rate']
            metrics_by_date = metrics_by_date.merge(positive_by_date, on='Date', how='left')
        
        # TIME SERIES CHARTS
        st.markdown("## 📊 Time-Series Analysis")
        
        # Chart 1: Kaysun Mention Rate Over Time
        st.markdown("### 1️⃣ Kaysun Mention Rate Trend")
        st.caption("Shows the percentage of LLM responses that mention Kaysun over time")
        
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(
            x=metrics_by_date['Date'],
            y=metrics_by_date['Mention_Rate'],
            mode='lines+markers',
            name='Mention Rate',
            line=dict(color='#e64626', width=3),
            marker=dict(size=8)
        ))
        
        # Add trend line
        if len(metrics_by_date) > 1:
            z = np.polyfit(range(len(metrics_by_date)), metrics_by_date['Mention_Rate'], 1)
            p = np.poly1d(z)
            fig1.add_trace(go.Scatter(
                x=metrics_by_date['Date'],
                y=p(range(len(metrics_by_date))),
                mode='lines',
                name='Trend',
                line=dict(color='gray', width=2, dash='dash')
            ))
        
        fig1.update_layout(
            xaxis_title="Date",
            yaxis_title="Mention Rate (%)",
            hovermode='x unified',
            height=400
        )
        
        st.plotly_chart(fig1, use_container_width=True)
        
        # Show trend direction
        if len(metrics_by_date) > 1:
            first_value = metrics_by_date['Mention_Rate'].iloc[0]
            last_value = metrics_by_date['Mention_Rate'].iloc[-1]
            change = last_value - first_value
            
            if change > 0:
                st.success(f"📈 **Trending UP**: Mention rate increased by {abs(change):.1f}% from {first_value:.1f}% to {last_value:.1f}%")
            elif change < 0:
                st.error(f"📉 **Trending DOWN**: Mention rate decreased by {abs(change):.1f}% from {first_value:.1f}% to {last_value:.1f}%")
            else:
                st.info(f"➡️ **Stable**: Mention rate remained at {first_value:.1f}%")
        
        st.markdown("---")
        
        # Chart 2: First Third Position Rate
        if 'First_Third_Rate' in metrics_by_date.columns:
            st.markdown("### 2️⃣ First Third Position Rate Trend")
            st.caption("Shows how often CPS appears in the first third of responses (early mentions are better)")
            
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(
                x=metrics_by_date['Date'],
                y=metrics_by_date['First_Third_Rate'],
                mode='lines+markers',
                name='First Third Rate',
                line=dict(color='#28a745', width=3),
                marker=dict(size=8)
            ))
            
            fig2.update_layout(
                xaxis_title="Date",
                yaxis_title="First Third Position Rate (%)",
                hovermode='x unified',
                height=400
            )
            
            st.plotly_chart(fig2, use_container_width=True)
            
            st.markdown("---")
        
        # Chart 3: Positive Context Rate
        if 'Positive_Rate' in metrics_by_date.columns:
            st.markdown("### 3️⃣ Positive Context Rate Trend")
            st.caption("Shows the percentage of CPS mentions with positive sentiment")
            
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(
                x=metrics_by_date['Date'],
                y=metrics_by_date['Positive_Rate'],
                mode='lines+markers',
                name='Positive Context Rate',
                line=dict(color='#007bff', width=3),
                marker=dict(size=8)
            ))
            
            fig3.update_layout(
                xaxis_title="Date",
                yaxis_title="Positive Context Rate (%)",
                hovermode='x unified',
                height=400
            )
            
            st.plotly_chart(fig3, use_container_width=True)
            
            st.markdown("---")
        
        # Chart 4: Multi-Metric Comparison
        st.markdown("### 4️⃣ Multi-Metric Performance Dashboard")
        st.caption("Compare all key metrics on one chart")
        
        fig4 = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Mention Rate (%)', 'First Third Rate (%)', 
                          'Positive Context (%)', 'Response Count'),
            vertical_spacing=0.12,
            horizontal_spacing=0.1
        )
        
        # Mention Rate
        fig4.add_trace(
            go.Scatter(x=metrics_by_date['Date'], y=metrics_by_date['Mention_Rate'],
                      mode='lines+markers', name='Mention Rate',
                      line=dict(color='#e64626')),
            row=1, col=1
        )
        
        # First Third Rate
        if 'First_Third_Rate' in metrics_by_date.columns:
            fig4.add_trace(
                go.Scatter(x=metrics_by_date['Date'], y=metrics_by_date['First_Third_Rate'],
                          mode='lines+markers', name='First Third',
                          line=dict(color='#28a745')),
                row=1, col=2
            )
        
        # Positive Context Rate
        if 'Positive_Rate' in metrics_by_date.columns:
            fig4.add_trace(
                go.Scatter(x=metrics_by_date['Date'], y=metrics_by_date['Positive_Rate'],
                          mode='lines+markers', name='Positive',
                          line=dict(color='#007bff')),
                row=2, col=1
            )
        
        # Response Count
        fig4.add_trace(
            go.Bar(x=metrics_by_date['Date'], y=metrics_by_date['Response_Count'],
                   name='Response Count', marker_color='#6c757d'),
            row=2, col=2
        )
        
        fig4.update_layout(height=700, showlegend=False)
        
        st.plotly_chart(fig4, use_container_width=True)
        
        st.markdown("---")
        
        # Performance by LLM Source
        if 'Source' in df_dash.columns:
            st.markdown("### 5️⃣ Performance by LLM Platform")
            st.caption("Compare how different LLMs mention CPS over time")
            
            mention_by_source_date = df_dash.groupby(['Upload_Date_Only', 'Source']).apply(
                lambda x: (x['Kaysun_Mentioned'].sum() / len(x) * 100) if 'Kaysun_Mentioned' in x.columns else 0
            ).reset_index(name='Mention_Rate')
            
            fig5 = px.line(
                mention_by_source_date,
                x='Upload_Date_Only',
                y='Mention_Rate',
                color='Source',
                markers=True,
                title='Mention Rate by LLM Platform Over Time'
            )
            
            fig5.update_layout(
                xaxis_title="Date",
                yaxis_title="Mention Rate (%)",
                height=400
            )
            
            st.plotly_chart(fig5, use_container_width=True)
            
            st.markdown("---")
        
        # Data table
        st.markdown("### 📋 Daily Metrics Table")
        st.caption("Detailed breakdown of metrics by date")
        
        st.dataframe(
            metrics_by_date.style.background_gradient(subset=['Mention_Rate'], cmap='RdYlGn'),
            use_container_width=True,
            height=400
        )
        
        # Export dashboard data
        st.markdown("---")
        st.download_button(
            "📥 Download Dashboard Data (CSV)",
            metrics_by_date.to_csv(index=False),
            "kaysun_dashboard_metrics.csv",
            "text/csv",
            help="Download the aggregated metrics for further analysis"
        )
    
    else:
        st.info("👆 Enter your Google Sheet URL above and click 'Load Data' to view the dashboard")
        
        st.markdown("---")
        st.markdown("### 📖 How to Use This Dashboard")
        st.markdown("""
        1. **Upload data regularly** from Tab 1 to build your time-series dataset
        2. **Paste your Google Sheet URL** in the input box above
        3. **Click 'Load Data'** to load historical data
        4. **Analyze trends** to see if CPS's visibility is improving
        
        **Key Metrics Tracked:**
        - 📊 **Mention Rate**: How often CPS appears in LLM responses
        - 🥇 **First Third Rate**: How often CPS appears early in responses
        - 😊 **Positive Context**: Sentiment of CPS mentions
        - ⏱️ **Response Time**: Average LLM response speed
        - 🏢 **By Platform**: Performance across different LLMs
        """)

# ─── FOOTER ─────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("""
<div style='text-align:center; color:#666; font-size:0.9rem; padding:2rem 0;'>
    <p><strong>Kaysun LLM Search Visibility Tool</strong></p>
    <p>AI-Powered Competitive Intelligence • Brand Visibility Analytics</p>
    <p>Powered by OpenAI, Google Gemini, and Perplexity AI</p>
    <p style='font-size:0.8rem; margin-top:1rem;'>
        <a href='https://www.kaysun.com' target='_blank' style='color:#e64626;'>Kaysun</a>
        | Custom Injection Molding Experts
    </p>
</div>
""", unsafe_allow_html=True)

# ─── SIDEBAR TIPS ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("---")
    st.subheader("💡 Pro Tips")
    
    tips = [
        "**Start with predefined queries** for comprehensive baseline analysis",
        "**Compare branded vs non-branded** to measure organic visibility",
        "**Track position over time** to measure content impact",
        "**Monitor competitor mentions** to identify competitive gaps",
        "**Export results regularly** to build historical trends"
    ]
    
    for tip in tips:
        st.markdown(f"• {tip}")
    
    st.markdown("---")
    st.subheader("🎯 About This Tool")
    st.markdown("""
    This tool helps Kaysun monitor how Large Language Models (ChatGPT, Gemini, Perplexity) 
    respond to queries related to custom injection molding and plastic manufacturing services.
    
    **Key Metrics:**
    - Mention Rate: How often Kaysun appears
    - Position: Where in responses Kaysun appears
    - Context: Sentiment of Kaysun mentions
    - Competition: Other agencies mentioned
    """)

# ─── SESSION STATE INITIALIZATION ─────────────────────────────────────────
if 'template_query' not in st.session_state:
    st.session_state.template_query = ''

if 'run_triggered' not in st.session_state:
    st.session_state.run_triggered = False

if 'use_predefined' not in st.session_state:
    st.session_state.use_predefined = False

if 'latest_results' not in st.session_state:
    st.session_state.latest_results = None
