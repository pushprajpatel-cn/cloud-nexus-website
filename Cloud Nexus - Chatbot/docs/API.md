# API Reference

## Search Tools

### `search_employee_records(query: str) -> List[Document]`

Searches for employee profiles using semantic similarity search.

**Parameters:**
- `query` (str): Natural language query or employee ID

**Returns:**
- `List[Document]`: List of matching employee records with metadata

**Example:**
```python
from tools.query_tools import search_employee_records

# Natural language search
results = search_employee_records("Find the CTO")
# Returns: [Document(page_content="Yash...", metadata={...}), ...]

# Direct ID search
results = search_employee_records("EMP-101")
# Returns: Specific employee record

# Department search
results = search_employee_records("employees in Engineering")
# Returns: All engineering employees
```

**Metadata Available:**
```python
{
    "source_type": "employee",
    "employee_id": "EMP-001",
    "name": "John Doe",
    "department": "Engineering",
    "designation": "Senior Engineer",
    "email": "john.doe@company.com",
    "source_file": "cloud_nexus_team_directory.json"
}
```

---

### `search_documents(query: str) -> List[Document]`

Searches for relevant sections in PDF documents.

**Parameters:**
- `query` (str): Natural language question or search term

**Returns:**
- `List[Document]`: Top 5 most relevant document chunks

**Example:**
```python
from tools.query_tools import search_documents

results = search_documents("What is the leave policy?")
# Returns: Policy document excerpts
```

**Metadata Available:**
```python
{
    "source_type": "pdf",
    "source_file": "employee_handbook.pdf",
    "page": 3,
    "chunk_index": 2
}
```

---

## Vector Store Functions

### `get_vector_store()`

Get or initialize the FAISS vector store.

**Returns:**
- `FAISS`: Vector store instance

**Example:**
```python
from vector_store.database import get_vector_store

db = get_vector_store()
# Returns: FAISS instance (loaded from disk or newly created)
```

---

### `add_documents_to_store(file_path: str, documents: List[Document])`

Add documents to the vector store.

**Parameters:**
- `file_path` (str): Source file path
- `documents` (List[Document]): Documents to add

**Returns:**
- `Tuple[int, int]`: (num_deleted, num_added)

**Example:**
```python
from vector_store.database import add_documents_to_store
from data_loaders.json_loader import load_employee_json

docs = load_employee_json("employees.json")
deleted, added = add_documents_to_store("employees.json", docs)
print(f"Deleted {deleted} old records, added {added} new ones")
```

---

### `delete_documents_by_file(file_path: str)`

Remove all documents from a specific file.

**Parameters:**
- `file_path` (str): Source file path to remove

**Example:**
```python
from vector_store.database import delete_documents_by_file

delete_documents_by_file("old_employees.json")
# Removes all records from that file
```

---

### `get_collection_stats()`

Get statistics about the vector store.

**Returns:**
```python
{
    "total_records": 148,
    "employee_records": 148,
    "pdf_records": 0,
    "file_count": 1,
    "ingested_files": ["cloud_nexus_team_directory.json"]
}
```

**Example:**
```python
from vector_store.database import get_collection_stats

stats = get_collection_stats()
print(f"Total records: {stats['total_records']}")
print(f"Files managed: {stats['ingested_files']}")
```

---

## Data Loaders

### `load_employee_json(file_path: str) -> List[Document]`

Parse employee data from JSON file.

**Parameters:**
- `file_path` (str): Path to JSON file

**Returns:**
- `List[Document]`: Documents with employee metadata

**Example:**
```python
from data_loaders.json_loader import load_employee_json

documents = load_employee_json("employees.json")
# Returns list of employee documents
```

**JSON Format Supported:**
```json
[
  {
    "employee_id": "EMP-001",
    "name": "John Doe",
    "department": "Engineering",
    "designation": "Senior Engineer",
    "email": "john@company.com",
    "skills": ["Python", "React", "AWS"]
  }
]
```

---

### `load_pdf_documents(file_path: str) -> List[Document]`

Parse and chunk PDF documents.

**Parameters:**
- `file_path` (str): Path to PDF file

**Returns:**
- `List[Document]`: Document chunks with page metadata

**Example:**
```python
from data_loaders.pdf_loader import load_pdf_documents

docs = load_pdf_documents("handbook.pdf")
# Returns chunks with page numbers preserved
```

---

## Agent State

### `AgentState` (TypedDict)

State object passed through LangGraph workflow.

**Fields:**
```python
{
    "messages": list[BaseMessage],      # Chat history
    "query": str,                        # Current query
    "route": str,                        # Routing decision (employee/pdf/general)
    "context": list[Document],          # Retrieved documents
    "response": str,                     # Final response
    "sources": list[str]                # Citation sources
}
```

---

## Configuration

### Environment Variables

Set in `.env` file:

```env
# Required
GROQ_API_KEY=your_groq_api_key

# Optional (defaults shown)
GROQ_MODEL_NAME=llama-3.3-70b-versatile
PERSIST_DIRECTORY=./faiss_db
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
```

### Settings

Access via `config.settings`:

```python
from config.settings import (
    BASE_DIR,
    GROQ_MODEL_NAME,
    PERSIST_DIRECTORY,
    EMBEDDING_MODEL_NAME,
    MAX_TOKENS
)
```

---

## Example: Complete Workflow

```python
from vector_store.database import get_vector_store, add_documents_to_store
from data_loaders.json_loader import load_employee_json
from tools.query_tools import search_employee_records

# 1. Load employee data
documents = load_employee_json("employees.json")

# 2. Add to vector store
deleted, added = add_documents_to_store("employees.json", documents)
print(f"Added {added} employee records")

# 3. Search
results = search_employee_records("Find the engineering manager")

# 4. Display results
for doc in results:
    print(f"Name: {doc.metadata.get('name')}")
    print(f"Role: {doc.metadata.get('designation')}")
    print(f"Email: {doc.metadata.get('email')}")
    print("---")
```

---

## Error Handling

### Common Errors

```python
# Error: API key not set
FileNotFoundError: .env file not found

# Solution: Create .env with GROQ_API_KEY

# Error: Vector store not initialized
ValueError: FAISS index not found

# Solution: Run python scripts/init_data.py

# Error: Module not found
ModuleNotFoundError: No module named 'langchain'

# Solution: pip install -r requirements.txt
```

---

See [ARCHITECTURE.md](ARCHITECTURE.md) for system design details.
