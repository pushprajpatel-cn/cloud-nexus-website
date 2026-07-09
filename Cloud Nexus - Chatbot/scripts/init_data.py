#!/usr/bin/env python3
"""
Initialize Vector Store with all company data sources.

This script loads all company JSON files (team directory, knowledge base,
HR policies, company profile, etc.) and populates the FAISS vector store.
Run this once when setting up the project or when you have updated source data.
"""
import sys
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# JSON files to ingest and the loader function to use for each.
# knowledge_base.json uses a dedicated Q&A loader; everything else uses
# the generic/team-directory-aware loader.
_KB_FILENAME = "knowledge_base.json"


def init_vector_store():
    """Load all company data from the data/ directory and add to FAISS."""
    try:
        from config.settings import BASE_DIR
        from vector_store.database import reset_vector_store, add_documents_to_store, get_collection_stats
        from data_loaders.json_loader import load_employee_json, load_knowledge_base_json
    except ImportError as e:
        print(f"❌ Import Error: {e}")
        print("Make sure you're running this from the project root directory")
        return False

    data_dir = BASE_DIR / "data"
    if not data_dir.exists():
        print(f"❌ Data directory not found: {data_dir}")
        return False

    # Collect all JSON files in the data directory
    json_files = sorted(data_dir.glob("*.json"))
    if not json_files:
        print(f"❌ No JSON files found in: {data_dir}")
        return False

    print(f"📁 Found {len(json_files)} JSON file(s) in {data_dir}")

    try:
        # Reset the existing index and rebuild cleanly
        reset_vector_store()

        total_added = 0
        for json_file in json_files:
            print(f"\n🔄 Loading: {json_file.name}")
            try:
                if json_file.name == _KB_FILENAME:
                    documents = load_knowledge_base_json(str(json_file))
                else:
                    documents = load_employee_json(str(json_file))

                if not documents:
                    print(f"   ⚠️  No documents extracted from {json_file.name}, skipping.")
                    continue

                print(f"   ✅ Loaded {len(documents)} document(s)")
                print(f"   🔄 Converting to vectors and storing in FAISS...")
                num_deleted, num_added = add_documents_to_store(str(json_file), documents)
                print(f"   ✅ Stored {num_added} vector(s)")
                total_added += num_added

            except Exception as e:
                print(f"   ❌ Error loading {json_file.name}: {e}")
                logger.exception("Detailed error for %s:", json_file.name)

        # Show final statistics
        stats = get_collection_stats()
        print(f"\n📊 Vector Store Statistics:")
        print(f"   Total Records  : {stats['total_records']}")
        print(f"   Employee Records: {stats['employee_records']}")
        print(f"   PDF Records    : {stats['pdf_records']}")
        print(f"   Ingested Files : {stats['file_count']}")
        if stats['ingested_files']:
            for f in stats['ingested_files']:
                print(f"      - {f}")

        print(f"\n✅ Total vectors added across all sources: {total_added}")
        return True

    except Exception as e:
        print(f"❌ Error initializing vector store: {e}")
        logger.exception("Detailed error:")
        return False


if __name__ == "__main__":
    print("Initializing Vector Store with all company data sources...\n")
    success = init_vector_store()

    if success:
        print("\nVector store successfully initialized!")
        print("Next step: python -m streamlit run app.py")
        sys.exit(0)
    else:
        print("\nFailed to initialize vector store")
        sys.exit(1)
