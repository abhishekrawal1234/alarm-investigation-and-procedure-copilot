import hashlib
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import (
    PROJECT_ROOT,
    get_namespace,
    get_pinecone_index,
)


DOCUMENTS_DIR = PROJECT_ROOT / "rag" / "documents"

# Assign an asset type to each sample document.
DOCUMENT_ASSET_TYPES = {
    "pump_maintenance.md": "pump",
    "compressor_troubleshooting.md": "compressor",
}


def extract_chunks(path: Path) -> list[dict]:
    """
    Split a Markdown document by section, then recursively split
    longer sections into smaller chunks.
    """
    text = path.read_text(encoding="utf-8")

    # First preserve the Markdown section headings.
    parts = re.split(r"(?m)^##\s+(.+?)\s*$", text)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
        length_function=len,
    )

    # Documents not in the mapping are marked as general.
    asset_type = DOCUMENT_ASSET_TYPES.get(path.name, "general")

    chunks = []

    for position in range(1, len(parts), 2):
        section = parts[position].strip()
        content = parts[position + 1].strip()

        if not content:
            continue

        # Split this section into smaller pieces if needed.
        section_chunks = splitter.split_text(content)

        for chunk_number, chunk_text in enumerate(section_chunks):
            # Include the chunk number so chunks in the same section
            # get different IDs.
            identity = (
                f"{path.name}:{position}:{section}:{chunk_number}"
            )

            chunk_id = hashlib.sha256(
                identity.encode("utf-8")
            ).hexdigest()

            chunks.append(
                {
                    "_id": chunk_id,
                    "chunk_text": chunk_text,
                    "document": path.name,
                    "section": section,
                    "chunk_number": chunk_number,
                    "asset_type": asset_type,
                }
            )

    return chunks


def ingest_documents() -> int:
    """
    Read Markdown documents and upload their sections to Pinecone.

    Pinecone creates embeddings using the model configured on the index.
    """
    document_paths = sorted(DOCUMENTS_DIR.glob("*.md"))

    if not document_paths:
        raise ValueError(
            f"No Markdown documents found in {DOCUMENTS_DIR}"
        )

    chunks = []

    for path in document_paths:
        chunks.extend(extract_chunks(path))

    if not chunks:
        raise ValueError(
            "No sections found. Add headings like '## High vibration'."
        )

    index = get_pinecone_index()

    # This is one batch for the small demo corpus.
    index.documents.upsert(
        namespace=get_namespace(),
        documents=chunks,
    )

    return len(chunks)


if __name__ == "__main__":
    count = ingest_documents()
    print(f"Uploaded {count} document sections to Pinecone.")