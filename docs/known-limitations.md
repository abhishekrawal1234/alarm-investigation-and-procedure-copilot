# Known Limitations

- **Simulated data:** The Alarm Management API and procedure documents are demonstration data.
- **Pagination:** The `get_alarms` tool retrieves one page per call. The investigation does not automatically collect every page.
- **Retries:** The MCP server has a request timeout but does not automatically retry failed API calls.
- **Severity defaults:** When no minimum severity is provided, summary and correlation use different defaults.
- **Retrieval scores:** Document retrieval returns ranked passages but does not apply a minimum relevance-score threshold.
- **Index refresh:** Re-ingestion upserts current chunks but does not automatically remove chunks that are no longer present in changed or deleted documents.
- **Generated answers:** Gemini responses can vary and may contain unsupported statements. Citations and source data should be checked.
- **External services:** Document retrieval and answer generation depend on Pinecone and Gemini availability and credentials.
- **Docker:** The Docker configuration has not been validated on the development machine.
- **API coverage:** Not every endpoint in the supplied Postman collection has been individually verified in the documented test runs.