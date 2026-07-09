# 🤖 Cloud Nexus - AI Chatbot for Corporate Systems

**A RAG-based multi-agent AI chatbot for internal corporate systems. Search employee profiles and company policies with semantic understanding.**

---

## ✨ Features

- 🔍 **Semantic Search** - Find employees and policies using natural language
- 👥 **Employee Lookup** - Quick access to 148+ employee profiles
- 📋 **Policy Q&A** - Ask about company policies and handbooks
- 🤖 **Multi-Agent** - Intelligent routing to specialized agents
- 💾 **Persistent Storage** - FAISS vector database for fast retrieval
- 🎯 **Smart Formatting** - User-friendly responses with emojis and sections

---

## 🚀 Quick Start

### 1. Setup (2 minutes)

```bash
# Install dependencies
pip install -r requirements.txt

# Create .env with your Groq API key
echo GROQ_API_KEY=your_key_here > .env

# Initialize vector database
python scripts/init_data.py
```

### 2. Run (1 command)

```bash
python -m streamlit run app.py
```

Then open: http://localhost:8501

---

## 📚 Usage Examples

### Find Employee Info
```
User: "Tell me about Yash"
Bot: Returns CTO profile with skills, contact, join date, professional intro
```

### Search by Role
```
User: "Who is the HR Manager?"
Bot: Finds person in that role with full profile
```

### General Questions
```
User: "Hi, how are you?"
Bot: Friendly greeting + helps you know what to ask
```

### Company Policies
```
User: "What's the leave policy?"
Bot: Retrieves relevant policy sections with source citations
```

---

## 🏗️ Architecture

### System Design

The chatbot uses a **multi-agent orchestration pattern** with LangGraph:

```
User Query
   ↓
[Router Agent] → Classify query type (employee/pdf/general)
   ↓
[Specialized Agent]
   ├─ Employee Agent → Vector search in employee profiles
   ├─ Document QA Agent → Vector search in policies
   └─ General Agent → Direct response
   ↓
[Response Generator] → Format with citations & emojis
   ↓
Display in UI
```

### Key Components

| Component | Purpose | Technology |
|-----------|---------|------------|
| **Vector Store** | Fast semantic search | FAISS + HuggingFace |
| **Agents** | Query routing & handling | LangGraph |
| **LLM** | Response generation | Groq (llama-3.3-70b) |
| **UI** | Chat interface | Streamlit |

---

## 📁 Project Structure

```
Cloud Nexus/
├── app.py                           # Main Streamlit UI
├── requirements.txt                 # Dependencies  
├── .env                            # API keys (create this)
├── cloud_nexus_team_directory.json # Employee data
│
├── config/
│   └── settings.py                 # Configuration
├── agents/                         # Multi-agent system
│   ├── router.py                  # Query classification
│   ├── employee_agent.py          # Employee search
│   ├── doc_qa_agent.py            # PDF QA
│   ├── response_generator.py      # Response formatting
│   ├── graph.py                   # LangGraph workflow
│   └── state.py                   # Agent state
├── tools/
│   └── query_tools.py             # Vector search tools
├── vector_store/
│   └── database.py                # FAISS operations
├── data_loaders/
│   ├── json_loader.py             # Employee parser
│   └── pdf_loader.py              # PDF parser
├── scripts/
│   └── init_data.py               # Initialize database
└── docs/
    ├── ARCHITECTURE.md            # Detailed design
    ├── SETUP.md                   # Installation guide
    └── API.md                     # API reference
```

---

## ⚙️ Setup

### Prerequisites
- Python 3.8+
- Groq API key (free at [console.groq.com](https://console.groq.com))

### Installation

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API key**
   ```bash
   # Create .env file with:
   GROQ_API_KEY=your_groq_api_key
   ```

3. **Initialize database**
   ```bash
   python scripts/init_data.py
   ```
   
   This loads employee data and creates vector index.

4. **Start application**
   ```bash
   python -m streamlit run app.py
   ```

See [docs/SETUP.md](docs/SETUP.md) for detailed setup instructions.

---

## 🔧 Tech Stack

| Component | Technology |
|-----------|-----------|
| **Framework** | Streamlit + LangGraph |
| **Vector DB** | FAISS (Facebook AI Similarity Search) |
| **Embeddings** | HuggingFace all-MiniLM-L6-v2 |
| **LLM** | Groq (llama-3.3-70b-versatile) |
| **Data** | LangChain + PyPDF |
| **Orchestration** | LangGraph (0.1.0+) |

---

## 📊 Performance

| Operation | Time |
|-----------|------|
| First load | ~3-5s (model caching) |
| Vector search | <500ms |
| LLM generation | 1-2s |
| Total response | 2-3s |

---

## 📖 Documentation

| Document | Purpose |
|----------|---------|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design & components |
| [SETUP.md](docs/SETUP.md) | Installation & configuration |
| [API.md](docs/API.md) | Available tools & functions |

---

## 🎯 Current Status

✅ **Production Ready**
- 148+ employee records indexed
- FAISS vector store operational
- Multi-agent routing functional
- Improved response formatting
- Clean organized codebase

---

## 🚨 Troubleshooting

**Q: No results on search?**
```bash
python scripts/init_data.py
```

**Q: API key error?**
- Create `.env` file with your Groq API key
- Restart the application

**Q: Port 8501 in use?**
```bash
streamlit run app.py --server.port 8502
```

See [docs/SETUP.md](docs/SETUP.md#troubleshooting) for more solutions.

---

## 🧹 Recent Updates

✅ Fixed FAISS compatibility in all query tools  
✅ Removed unused dependencies  
✅ Organized codebase with scripts/ and docs/  
✅ Improved prompt formatting and responses  
✅ Created comprehensive documentation  
✅ Cleaned architecture for scalability  

---

## 📄 License

Internal use - Cloud Nexus Organization

---

**Need help?** Check [docs/](docs/) folder or review [ARCHITECTURE.md](docs/ARCHITECTURE.md).

