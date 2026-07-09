# Setup & Installation Guide

## Prerequisites

- Python 3.8+
- Groq API key (for LLM)
- ~2GB disk space (for FAISS index + embeddings model)

## Step 1: Clone/Setup

```bash
cd "C:\Users\anura\OneDrive\Desktop\Cloud Nexus"
```

## Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

## Step 3: Configure Environment

Create `.env` file in project root:

```env
GROQ_API_KEY=your_groq_api_key_here
```

## Step 4: Initialize Data

```bash
python scripts/init_data.py
```

This will:
- Load employee data from `cloud_nexus_team_directory.json`
- Convert to embeddings
- Store in FAISS vector database
- Display statistics

**Output**:
```
📊 Vector Store Statistics:
   Total Records: 148
   Employee Records: 148
   PDF Records: 0
   Ingested Files: 1
      - cloud_nexus_team_directory.json
```

## Step 5: Run Application

```bash
python -m streamlit run app.py
```

Opens at: http://localhost:8501

## Troubleshooting

### "No module named 'langchain'"
```bash
pip install --upgrade -r requirements.txt
```

### "GROQ_API_KEY not found"
- Check `.env` file exists in project root
- Verify key is set correctly
- Restart app

### "FAISS index not found"
```bash
python scripts/init_data.py
```

### "Vector search returning no results"
- Ensure initialization completed successfully
- Check Knowledge Stats in sidebar
- Try re-running init_data.py

## Next Steps

- Check ARCHITECTURE.md for system overview
- See API.md for available tools
- Review examples in docs/

## Performance

- First query: ~2-3s (model loading)
- Subsequent queries: ~1s (cached model)
- Vector search: <500ms
- LLM response generation: ~1-2s
