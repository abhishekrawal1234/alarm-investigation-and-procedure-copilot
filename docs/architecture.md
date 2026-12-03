# Architecture

The Alarm Investigation Copilot combines alarm data from a simulated API with guidance retrieved from maintenance documents.

## Components

- **Streamlit interface:** Accepts the investigation question, asset name, date range, and displays the results.
- **Investigation orchestration:** Coordinates MCP calls, document retrieval, and answer generation.
- **MCP client:** Discovers and invokes the tools exposed by the MCP server.
- **MCP server:** Calls the Alarm Management API simulator.
- **Alarm API simulator:** Returns sample asset, alarm, summary, correlation, and recommendation data.
- **Pinecone:** Stores and retrieves indexed document passages.
- **Gemini:** Generates an answer using the retrieved alarm data and document evidence.

## Request Flow

1. The user submits an investigation from the Streamlit interface.
2. The MCP client connects to the MCP server and discovers available tools.
3. The copilot resolves the asset name to an asset ID.
4. The copilot retrieves asset metadata, active alarms, a historical summary, correlations, and recommendations through MCP.
5. The copilot searches Pinecone for relevant document passages.
6. Gemini receives the alarm data and retrieved passages and generates an answer.
7. The interface displays the answer, document sources, and MCP tool-call trace.

## Diagram

```mermaid
flowchart TD
    User[User] --> UI[Streamlit interface]
    UI --> Orchestration[Investigation orchestration]

    Orchestration -->|Tool calls| Client[MCP client]
    Client -->|MCP over stdio| Server[MCP server]
    Server -->|Authenticated requests| API[Alarm API simulator]
    API -->|Alarm data| Server
    Server -->|Tool results| Client
    Client -->|Results| Orchestration

    Documents[Markdown documents] --> Ingestion[Ingestion script]
    Ingestion -->|Chunks and metadata| Pinecone[Pinecone index]
    Orchestration -->|Search query| Retrieval[Document retrieval]
    Retrieval -->|Search| Pinecone
    Pinecone -->|Relevant passages| Retrieval
    Retrieval -->|Passages and citations| Orchestration

    Orchestration -->|Alarm data and passages| Gemini[Gemini]
    Gemini -->|Generated answer| Orchestration
    Orchestration -->|Answer and trace| UI
```

## Document Ingestion

The ingestion script reads Markdown documents from `rag/documents/`, splits them into chunks, adds metadata, and uploads them to Pinecone. Pinecone generates embeddings using the model configured on the index.

## Configuration

The application reads its configuration and credentials from environment variables and the local `.env` file. The MCP server uses the configured bearer token when calling the Alarm API simulator.

## Traceability

The interface displays discovered MCP tools and the arguments and results of tool calls. A trace ID is passed through the MCP calls to the simulator.