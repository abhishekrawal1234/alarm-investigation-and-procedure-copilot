from rag.config import (
    get_namespace,
    get_pinecone_index,
)


def retrieve(
    query: str,
    limit: int = 3,
    document: str | None = None,
    asset_type: str | None = None,
) -> list[dict]:
    """
    Search Pinecone and return document passages with source details.

    Optionally filter by document filename and asset type.
    """
    if not query.strip():
        return []

    if limit < 1:
        raise ValueError("limit must be at least 1.")

    index = get_pinecone_index()

    search_options = {
        "namespace": get_namespace(),
        "top_k": limit,
        "score_by": [
            {
                "type": "embed",
                "fields": ["chunk_text"],
                "query": query,
            }
        ],
        "include_fields": [
            "chunk_text",
            "document",
            "section",
        ],
    }

    filters = []

    if document:
        filters.append(
            {"document": {"$eq": document}}
        )

    if asset_type:
        # Include asset-specific documents and general guidance.
        filters.append(
            {"asset_type": {"$in": [asset_type, "general"]}}
        )

    if len(filters) == 1:
        search_options["filter"] = filters[0]

    elif len(filters) > 1:
        search_options["filter"] = {"$and": filters}

    response = index.documents.search(**search_options)

    results = []

    for match in response.matches:
        document_name = getattr(match, "document", "unknown")
        section = getattr(match, "section", "unknown")
        text = getattr(match, "chunk_text", "")

        results.append(
            {
                "document": document_name,
                "section": section,
                "text": text,
                "score": match.score,
                "citation": f"{document_name} — {section}",
            }
        )

    return results