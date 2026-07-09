import logging
from pathlib import Path
from typing import List
from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)





def load_pdf_document(file_path: str, chunk_size: int = 900, chunk_overlap: int = 200) -> List[Document]:
    """
    Loads and splits a PDF document into text chunks.
    Ensures metadata contains the page number, source filename, and source type.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error(f"PDF file not found at {file_path}")
        return []

    try:
        reader = PdfReader(str(file_path))
    except Exception as e:
        logger.error(f"Error loading PDF file {file_path}: {e}")
        return []

    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if not text.strip():
            continue

        page_content = f"Page {page_number} of {path.name}\n\n{text.strip()}"
        pages.append(Document(
            page_content=page_content,
            metadata={
                "source_type": "pdf",
                "source_file": path.name,
                "source_path": str(path.resolve()),
                "page": page_number,
            },
        ))

    if not pages:
        logger.warning(f"No extractable text found in PDF: {file_path}")
        return []

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )

    split_docs = []
    for doc in pages:
        chunks = text_splitter.split_text(doc.page_content)
        for chunk_index, chunk_text in enumerate(chunks):
            new_doc = Document(
                page_content=chunk_text,
                metadata={**doc.metadata, "chunk_index": chunk_index},
            )
            split_docs.append(new_doc)

    return split_docs
