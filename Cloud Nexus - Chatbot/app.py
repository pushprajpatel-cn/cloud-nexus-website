import os
import shutil
import streamlit as st
from pathlib import Path
from langchain_core.messages import HumanMessage, AIMessage
from config import settings
from vector_store.database import get_collection_stats, add_documents_to_store
from data_loaders.json_loader import load_employee_json
from data_loaders.pdf_loader import load_pdf_document
from agents.graph import get_chat_workflow
import requests

# Page Configuration
st.set_page_config(
    page_title="Cloud Nexus AI - Multi-Agent Chatbot",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Premium Styling
st.markdown("""
<style>
    /* Main Background & Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Elegant Title and Header styling */
    .app-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(135deg, #00f2fe 0%, #4facfe 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0px;
        letter-spacing: -0.5px;
    }
    .app-subtitle {
        font-size: 1.1rem;
        color: #8fa0c0;
        margin-top: 0px;
        margin-bottom: 30px;
    }
    
    /* Ingestion Status Info Cards */
    .metric-card {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 18px;
        margin-bottom: 12px;
        transition: transform 0.2s ease, border-color 0.2s ease;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
    }
    .metric-card:hover {
        border-color: rgba(0, 242, 254, 0.4);
        transform: translateY(-2px);
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        color: #00f2fe;
        line-height: 1;
        margin-bottom: 6px;
    }
    .metric-label {
        font-size: 0.85rem;
        color: #a0aec0;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    
    /* Routing Pill Badges */
    .badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        margin-bottom: 10px;
    }
    .badge-employee {
        background-color: rgba(79, 172, 254, 0.15);
        color: #00f2fe;
        border: 1px solid rgba(79, 172, 254, 0.3);
    }
    .badge-pdf {
        background-color: rgba(184, 109, 255, 0.15);
        color: #d78eff;
        border: 1px solid rgba(184, 109, 255, 0.3);
    }
    .badge-general {
        background-color: rgba(255, 255, 255, 0.05);
        color: #a0aec0;
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    
    /* Source list styling */
    .source-container {
        background: rgba(255, 255, 255, 0.02);
        border-left: 3px solid #00f2fe;
        padding: 10px 15px;
        margin-top: 10px;
        border-radius: 0 8px 8px 0;
        font-size: 0.9rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State
if "messages" not in st.session_state:
    st.session_state.messages = []
if "graph" not in st.session_state:
    try:
        st.session_state.graph = get_chat_workflow()
    except Exception as e:
        st.session_state.graph = None
        st.error(f"Failed to load agent workflow: {e}")

if "last_query_meta" not in st.session_state:
    st.session_state.last_query_meta = {}

# Sidebar Configuration
with st.sidebar:
    st.image("https://img.icons8.com/nolan/96/artificial-intelligence.png", width=80)
    st.markdown("<h2 style='margin-top:0px;'>Control Center</h2>", unsafe_allow_html=True)
    
    # 1. API Verification
    is_valid, msg = settings.validate_config()
    if not is_valid:
        st.error("🔑 API Key Missing")
        st.warning("Please create a `.env` file in the root directory and add `GROQ_API_KEY=your_key` to run the chatbot.")
    else:
        st.success("🔑 Groq API Connected")
        
    st.divider()
    
    # 2. File Uploading Section
    st.subheader("Ingest Data Sources")
    
    uploaded_json = st.file_uploader("Upload Employee JSON", type=["json"], accept_multiple_files=True)
    uploaded_pdf = st.file_uploader("Upload Company PDFs", type=["pdf"], accept_multiple_files=True)
    
    btn_index = st.button("🚀 Process and Index Data", use_container_width=True)
    
    # Ingestion Execution via FastAPI backend
    if btn_index:
        if not is_valid:
            st.error("Cannot index data: Groq API settings invalid.")
        elif not uploaded_json and not uploaded_pdf:
            st.warning("Please upload at least one JSON or PDF file first.")
        else:
            try:
                files = []
                # Prepare JSON files
                if uploaded_json:
                    for file in uploaded_json:
                        files.append(("json_files", (file.name, file.getvalue(), "application/json")))
                # Prepare PDF files
                if uploaded_pdf:
                    for file in uploaded_pdf:
                        files.append(("pdf_files", (file.name, file.getvalue(), "application/pdf")))
                response = requests.post(f"{settings.BACKEND_URL}/ingest", files=files)
                response.raise_for_status()
                result = response.json()
                st.success(result.get("message", "Ingestion completed."))
                st.toast(f"Added {result.get('added_records',0)} records, {result.get('added_chunks',0)} chunks.")
            except Exception as e:
                st.error(f"Ingestion failed: {e}")
                    
    st.divider()
    
    # 3. Database Statistics Display
    st.subheader("Knowledge Stats")
    # Retrieve stats from FastAPI backend
    try:
        response = requests.get(f"{settings.BACKEND_URL}/stats")
        response.raise_for_status()
        stats = response.json()
    except Exception as e:
        st.error(f"Failed to retrieve stats from backend: {e}")
        stats = {}
        stats.setdefault("total_records", 0)
    
    if stats.get("total_records", 0) > 0:
        st.info("📚 Previously indexed documents are persisted and available for direct queries without re-uploading.")
    
    # Render stats in elegant HTML cards
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats.get('employee_records',0)}</div>
        <div class="metric-label">Employee Records Ingested</div>
    </div>
    <div class="metric-card">
        <div class="metric-value">{stats.get('pdf_records',0)}</div>
        <div class="metric-label">PDF Context Chunks</div>
    </div>
    <div class="metric-card">
        <div class="metric-value">{stats.get('file_count',0)}</div>
        <div class="metric-label">Total Files Managed</div>
    </div>
    """, unsafe_allow_html=True)
    
    if stats.get("ingested_files"):
        with st.expander("Show Ingested Filenames"):
            for fname in stats["ingested_files"]:
                st.caption(f"📄 {fname}")
                
    # Clear chat button
    st.divider()
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.session_state.last_query_meta = {}
        st.rerun()

# Main Interface Layout
st.markdown('<h1 class="app-title">Cloud Nexus</h1>', unsafe_allow_html=True)
st.markdown('<p class="app-subtitle">RAG-based Multi-Agent AI Chatbot for Internal Corporate Systems</p>', unsafe_allow_html=True)

# Show persistent store guidance
if stats.get("total_records", 0) > 0:
    st.success("✅ Persistent knowledge loaded. Ask questions directly without re-uploading the same files.")

# Warning if vector store is empty
if stats.get("total_records", 0) == 0:
    st.info("💡 **Welcome!** To get started, upload some employee JSON records or PDF company handbooks in the sidebar and click **Process and Index Data**.")

# Display Chat History
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User Chat Input
if user_input := st.chat_input("Ask a question about employee records or company policies..."):
    # Chat via FastAPI backend
    if not is_valid:
        st.error("Please configure your `GROQ_API_KEY` in the `.env` file first.")
    else:
        try:
            # Send query to backend
            response = requests.post(f"{settings.BACKEND_URL}/chat", json={"query": user_input})
            response.raise_for_status()
            data = response.json()
            final_response = data.get("response", "")
            query_type = data.get("query_type", "general")
            retrieved_docs = data.get("retrieved_docs", [])
            
            # Record user message
            st.session_state.messages.append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.markdown(user_input)
            
            # Display assistant response
            with st.chat_message("assistant"):
                st.markdown(final_response)
            
            # Display sources if available
            if data.get("sources"):
                with st.expander("📎 Sources", expanded=False):
                    st.caption(data["sources"])
            
            # Store metadata for expander
            st.session_state.last_query_meta = {"query_type": query_type, "retrieved_docs": retrieved_docs}
            
            # Record assistant message
            st.session_state.messages.append({"role": "assistant", "content": final_response})
        except Exception as e:
            st.error(f"Chat request failed: {e}")

# Display Retrieved Metadata and Routing Expander
if st.session_state.last_query_meta:
    meta = st.session_state.last_query_meta
    q_type = meta.get("query_type", "general")
    docs = meta.get("retrieved_docs", [])
    
    st.divider()
    with st.expander("🛠️ Inspect Multi-Agent Execution & Context Sources", expanded=False):
        # Routing Badge
        if q_type == "employee":
            st.markdown('Route Decided: <span class="badge badge-employee">Employee Info Route</span>', unsafe_allow_html=True)
        elif q_type == "pdf":
            st.markdown('Route Decided: <span class="badge badge-pdf">Document QA Route</span>', unsafe_allow_html=True)
        else:
            st.markdown('Route Decided: <span class="badge badge-general">General Chat Route</span>', unsafe_allow_html=True)
            
        # Source contexts
        if docs:
            st.markdown("### Retrieved Source Documents:")
            for i, doc in enumerate(docs):
                # Support both dicts and objects with .metadata
                doc_meta = doc if isinstance(doc, dict) else getattr(doc, "metadata", {})
                src_type = doc_meta.get("source_type", "N/A")
                src_file = doc_meta.get("source_file", "Unknown")
                
                if src_type == "employee":
                    emp_id = doc_meta.get("employee_id", "N/A")
                    # Retrieve page content safely
                    content = doc.get("page_content", "") if isinstance(doc, dict) else getattr(doc, "page_content", "")
                    st.markdown(f"""
                    <div class="source-container">
                        <strong>Source {i+1}: Employee Record</strong><br/>
                        File: {src_file} | Employee ID: {emp_id}<br/>
                        <pre style='background:none; border:none; color:inherit; font-family:inherit; margin-top:5px; white-space:pre-wrap;'>{content}</pre>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    page = doc_meta.get("page", "N/A")
                    content = doc.get("page_content", "") if isinstance(doc, dict) else getattr(doc, "page_content", "")
                    st.markdown(f"""
                    <div class="source-container">
                        <strong>Source {i+1}: PDF Page {page}</strong><br/>
                        File: {src_file}<br/>
                        <p style='margin-top:5px; font-style:italic;'>{content[:400] if content else ""}...</p>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.markdown("*No database query was needed or executed for this route.*")
