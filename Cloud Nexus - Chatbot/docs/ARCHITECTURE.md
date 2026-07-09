# Cloud Nexus - Architecture & Codebase Guide

## 📋 Project Structure

```
Cloud Nexus/
├── app.py                              # Main Streamlit application
├── requirements.txt                    # Python dependencies
├── .env                               # Environment variables (API keys)
├── data/                              # Data directory
│   └── cloud_nexus_team_directory.json # Employee data source
├── config/                            # Configuration module
│   ├── __init__.py
│   └── settings.py                   # Project settings & constants
│
├── vector_store/                      # Vector database layer (FAISS)
│   ├── __init__.py
│   ├── database.py                   # Core vector store operations
│   └── README.md                     # Vector store documentation
│
├── data_loaders/                      # Data loading & parsing
│   ├── __init__.py
│   ├── json_loader.py                # Employee JSON parser
│   └── pdf_loader.py                 # PDF document parser
│
├── tools/                             # Search & query tools
│   ├── __init__.py
│   └── query_tools.py                # Vector similarity search tools
│
├── agents/                            # Multi-agent orchestration (LangGraph)
│   ├── __init__.py
│   ├── state.py                      # Agent state definitions
│   ├── router.py                     # Query classification router
│   ├── employee_agent.py             # Employee search agent
│   ├── doc_qa_agent.py               # Document QA agent
│   ├── response_generator.py         # Response formatting agent
│   ├── graph.py                      # LangGraph workflow
│   └── README.md                     # Agent architecture docs
│
├── scripts/                           # Utility scripts
│   ├── __init__.py
│   ├── init_data.py                  # Initialize vector store
│   └── README.md                     # Script documentation
│
├── faiss_db/                          # Vector store persistence
│
└── docs/                              # Documentation
    ├── ARCHITECTURE.md               # This file
    ├── SETUP.md                      # Setup & installation guide
    ├── API.md                        # API reference
    └── CONTRIBUTING.md               # Development guidelines
```

## 🏗️ Architecture Overview

### Layered Architecture

```
┌─────────────────────────────────────────────┐
│   PRESENTATION LAYER (Streamlit UI)        │
│   • Chat interface                         │
│   • File upload                            │
│   • Knowledge statistics                   │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│   APPLICATION LAYER (LangGraph Agent)      │
│   • Query routing                          │
│   • Agent orchestration                    │
│   • Response generation                    │
└──────────────────┬──────────────────────────┘
                   │
    ┌──────────────┴──────────────┐
    │                             │
┌───▼────────────────┐  ┌────────▼──────────┐
│  SEARCH LAYER      │  │  RAG RETRIEVAL    │
│  • Vector search   │  │  • Doc QA         │
│  • Similarity      │  │  • PDF parsing    │
│    matching        │  │                   │
└───┬────────────────┘  └────────┬──────────┘
    │                            │
└────┬────────────────┬──────────┘
     │                │
     └────────┬───────┘
              │
     ┌────────▼─────────────┐
     │   DATA LAYER         │
     │  • FAISS Vector DB   │
     │  • Metadata indexing │
     │  • Embeddings        │
     └──────────────────────┘
```

### Data Flow

```
1. USER QUERY (Chat)
   ↓
2. ROUTER → Classify query type (employee/pdf/general)
   ↓
3. AGENT SELECTION
   ├─ Employee Query → Employee Agent
   ├─ PDF Query → Document QA Agent
   └─ General Query → Direct Response
   ↓
4. RETRIEVAL (if needed)
   ├─ Vector similarity search (FAISS)
   └─ Metadata filtering
   ↓
5. RESPONSE GENERATION
   ├─ Format retrieved context
   ├─ Generate answer with LLM
   └─ Add citations
   ↓
6. DISPLAY IN UI
```

## 🔑 Key Components

### 1. Vector Store (`vector_store/database.py`)

**Purpose**: Centralized vector database management

**Functions**:
- `get_vector_store()` - Get/initialize FAISS instance
- `add_documents_to_store()` - Add documents with embeddings
- `delete_documents_by_file()` - Remove old documents before re-ingesting
- `get_collection_stats()` - Statistics about indexed documents

**Storage**: `faiss_db/` (FAISS-specific format)

**Features**:
- Global caching of vector store instance
- Automatic persistence to disk
- Metadata-based filtering (source_type, employee_id, etc.)
- HuggingFace embeddings (all-MiniLM-L6-v2 model)

### 2. Multi-Agent System (`agents/`)

**Router** (`router.py`)
- Classifies queries into: employee, pdf, general
- Uses LLM-based classification
- Fast path for direct responses

**Agents**:
- **Employee Agent**: Retrieves employee profiles from vector store
- **Document QA Agent**: Searches PDF documents
- **Response Generator**: Formats and generates final responses

**Graph** (`graph.py`)
- LangGraph state machine
- Conditional routing based on query type
- Sequential edge: Agent → Response Generator → End

### 3. Data Loading (`data_loaders/`)

**JSON Loader** (`json_loader.py`)
- Parses employee records from cloud_nexus_team_directory.json
- Handles nested JSON structures (departments)
- Auto-generates employee IDs
- Adds metadata (source_file, source_path, source_type)

**PDF Loader** (`pdf_loader.py`)
- Extracts text from PDF documents
- Chunks large documents (page-level)
- Maintains page metadata

### 4. Search Tools (`tools/query_tools.py`)

**search_employee_records()**
- Semantic search in employee database
- Supports direct ID lookup
- Returns metadata-filtered results (k=10)

**search_documents()**
- Semantic search in PDF documents
- Returns top-5 relevant chunks
- Maintains source/page references

## 🚀 Quick Start

### 1. Setup
```bash
pip install -r requirements.txt
python scripts/init_data.py
```

### 2. Run App
```bash
python -m streamlit run app.py
```

### 3. Use
- Ask about employees: "Who is Yash?"
- Ask about policies: "What's the leave policy?"
- General questions: "Hi, how are you?"

## 🔄 Data Flow Example

**Query**: "Tell me about Yash"

```
1. Router → "employee" classification
2. Employee Agent → search_employee_records("Tell me about Yash")
3. FAISS similarity search → Returns 10 employee records
4. Response Generator:
   - Format docs with emojis & sections
   - Generate professional response
   - Add citations
5. UI Display → Formatted employee profile
```

## 📊 Vector Store Details

**Vector Database**: FAISS (Facebook AI Similarity Search)
- **Why FAISS**: Fast exact matching + approximate searching
- **Embedding Model**: sentence-transformers/all-MiniLM-L6-v2 (384-dim vectors)
- **Search**: Cosine similarity
- **Persistence**: Disk-based index at `faiss_db/`

**Metadata Structure**:
```python
{
  "source_type": "employee" | "pdf",
  "source_file": "cloud_nexus_team_directory.json",
  "source_path": "/path/to/file",
  "employee_id": "EMP-XXXX",  # For employees
  "name": "Name",
  "department": "Dept",
  "page": 3,  # For PDFs
}
```

## 🎯 Best Practices

### Code Organization
- ✅ Separate concerns (data, logic, presentation)
- ✅ Module-based imports via `__init__.py`
- ✅ Clear naming conventions
- ✅ Type hints for functions

### Vector Store Management
- ✅ Always use `get_vector_store()` for consistency
- ✅ Metadata filtering for accurate results
- ✅ Periodic statistics checks
- ✅ Handle FAISS-specific API (not Chroma)

### Agent Development
- ✅ Stateless node functions
- ✅ Clear error handling
- ✅ Logging at key points
- ✅ Type hints on state

### Prompts
- ✅ Clear system prompts with examples
- ✅ Emoji usage for visual hierarchy
- ✅ Structured formatting guidance
- ✅ Citation requirements

## 🧹 Cleanup & Maintenance

**Removed**:
- ❌ load_data_to_faiss.py (replaced by scripts/init_data.py)
- ❌ torchvision dependency (unused)
- ❌ Chroma database completely removed

**Organized**:
- ✅ Created scripts/ directory for utilities
- ✅ Created docs/ directory for documentation
- ✅ Cleaned requirements.txt
- ✅ Improved FAISS compatibility

## 📝 Development Guidelines

The repository follows consistent standards for:
- Code style
- Type hints requirements
- Testing guidelines
- Commit conventions
