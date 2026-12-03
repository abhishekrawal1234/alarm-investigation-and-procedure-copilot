# Design Decisions

## Alarm API Simulator

The simulator provides sample asset and alarm data without requiring access to a real industrial system. FastAPI was used to expose the operations described in the supplied Postman collection.

## MCP Integration

The copilot accesses alarm data through a custom MCP server. The server exposes selected simulator operations as tools, while the investigation layer coordinates the calls.

The returned asset ID is passed to later tools, and returned alarm IDs are used to request recommendations.

## Document Retrieval

Maintenance documents are stored as Markdown files and split into chunks by section. Pinecone stores and retrieves the chunks using its integrated embedding functionality.

Document and section metadata are kept with each chunk so retrieved passages can be cited.

## Answer Generation

Gemini receives both the MCP results and retrieved document passages. The prompt asks it to distinguish API data from document evidence and describe possible causes without presenting them as established facts.

## Interface

Streamlit was used to provide an interface for running investigations and inspecting results, document sources, and MCP tool-call traces.

## Testing

The project includes API integration tests and end-to-end investigation tests. Postman collections were also used to manually exercise API requests and chaining flows.