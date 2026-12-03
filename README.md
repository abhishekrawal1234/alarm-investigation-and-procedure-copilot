# Alarm Investigation and Procedure Guidance Copilot

An alarm investigation copilot that combines simulated Alarm Management API data with maintenance-document retrieval. It uses a custom MCP server to access alarm data and retrieval-augmented generation (RAG) to provide evidence-backed guidance.

## Features

- Search for assets and retrieve asset metadata.
- Retrieve active alarms for a selected time range.
- Filter alarms by minimum severity.
- Summarize historical alarms and identify recurring patterns.
- Identify alarms that occurred close together.
- Retrieve operator recommendations from the Alarm API simulator.
- Retrieve relevant maintenance guidance from Pinecone.
- Generate an investigation report using Gemini.
- Display document citations, MCP tool discovery, and tool-call traces.

## Technology Stack

| Component | Technology |
|---|---|
| User interface | Streamlit |
| Alarm API simulator | FastAPI |
| MCP server and client | Python MCP SDK |
| Document retrieval | Pinecone |
| Answer generation | Google Gemini |
| Automated testing | pytest |
| Language | Python 3.11 |

## Architecture

The application combines structured alarm information and unstructured document evidence in one workflow:

1. The user enters a question and selects an asset and time range.
2. The copilot starts the MCP server and discovers its tools.
3. The MCP server retrieves data from the Alarm Management API simulator.
4. The copilot searches the Pinecone index for relevant document passages.
5. Gemini generates an answer using the retrieved API data and document evidence.
6. The Streamlit interface displays the answer, sources, and MCP execution trace.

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

## Project Structure

```text
alarm-investigation-copilot/
├── .github/
│   └── workflows/
│       └── ci.yml
├── apps/
│   ├── backend/
│   │   ├── routers/
│   │   │   ├── alarms.py
│   │   │   ├── analytics.py
│   │   │   ├── assets.py
│   │   │   ├── calculations.py
│   │   │   └── recommendations.py
│   │   ├── answer_generator.py
│   │   ├── auth.py
│   │   ├── data.py
│   │   ├── investigation.py
│   │   ├── main.py
│   │   ├── planner.py
│   │   └── pydantic_models.py
│   └── frontend/
│       └── app.py
├── docs/
│   ├── api-integration.md
│   ├── architecture.md
│   ├── design-decisions.md
│   ├── known-limitations.md
│   ├── mcp-tool-catalog.md
│   └── rag-design.md
├── mcp-servers/
│   └── alarm-management/
│       ├── server.py
│       └── test_client.py
├── rag/
│   ├── documents/
│   │   ├── compressor_troubleshooting.md
│   │   └── pump_maintenance.md
│   ├── ingestion/
│   │   └── ingest.py
│   ├── retrieval/
│   │   └── search.py
│   ├── tests/
│   │   └── try_rag.py
│   └── config.py
├── tests/
│   ├── e2e/
│   │   └── test_investigation_e2e.py
│   └── integration/
│       └── test_simulator_core.py
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── README.md
└── requirements.txt
```

## MCP Tools

The Alarm Management MCP server exposes the following tools:

| Tool | Purpose |
|---|---|
| `search_assets` | Search for assets by name. |
| `get_asset_metadata` | Retrieve asset details and related asset IDs. |
| `get_alarms` | Retrieve alarms for an asset with optional filters. |
| `get_alarm_summary` | Summarize historical alarms for an asset. |
| `correlate_alarms` | Identify alarms that occurred close together. |
| `get_operator_recommendations` | Retrieve recommended actions for an alarm. |

The copilot communicates with the MCP server using standard input/output. The MCP server then calls the Alarm Management API simulator.

## Prerequisites

- Python 3.11
- A Google API key with access to the configured Gemini model
- A Pinecone account and API key
- Internet access for Gemini and Pinecone

## Local Setup

Run the following commands from the project root in PowerShell.

### 1. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a local `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your own values:

- `ALARM_API_TOKEN`: local token used by the simulator and MCP server.
- `ALARM_API_BASE_URL`: URL of the locally running simulator.
- `GENERATION_MODEL`: Gemini model available to your API key.
- `GENERATION_API_KEY`: Google API key.
- `PINECONE_API_KEY`: your Pinecone API key.
- `PINECONE_INDEX_NAME`: name of the index in your Pinecone account.
- `PINECONE_NAMESPACE`: namespace used for the procedure documents.

Do not commit `.env` or real credentials to the repository.

### 4. Create the Pinecone index and ingest documents

You need your own Pinecone account and API key.

1. In the Pinecone console, create an index with integrated embedding.
2. Configure the index to use:
   - Embedding model: `llama-text-embed-v2`
   - Text field: `chunk_text`
3. Add your Pinecone details to the local `.env` file:

   ```env
   PINECONE_API_KEY=your-own-api-key
   PINECONE_INDEX_NAME=your-index-name
   PINECONE_NAMESPACE=procedures-filtered
   ```

4. From the project root, run:

   ```powershell
   python -m rag.ingestion.ingest
   ```

The ingestion script reads the sample Markdown documents from `rag/documents/`, splits them into chunks, adds metadata, and uploads them to the configured index and namespace.

**Create the index before running the ingestion script.** The script connects to an existing index; it does not create one.

The script processes content under `##` headings. New sample documents should use that format.

## Running the Application

Open two PowerShell terminals in the project root and activate the virtual environment in each:

```powershell
.\venv\Scripts\Activate.ps1
```

### Terminal 1: Start the Alarm API simulator

```powershell
uvicorn apps.backend.main:app --reload --port 8000
```

Check the health endpoint:

```text
http://127.0.0.1:8000/health
```

### Terminal 2: Start the Streamlit interface

```powershell
python -m streamlit run apps/frontend/app.py
```

Open the URL shown in the terminal, usually:

```text
http://localhost:8501
```

The copilot starts the MCP server when an investigation runs.

### Run the MCP server independently

From the project root:

```powershell
python mcp-servers/alarm-management/server.py
```

The server uses standard input/output transport and waits for an MCP client. The Alarm API simulator should also be running for tool calls to succeed.

## Example Investigation

In the Streamlit interface, enter an asset name, choose a time range containing sample alarms, and ask:

> Investigate recurring high-severity alarms for Boiler Feed Pump 101 over the last 90 days.

The report can include:

- Asset metadata.
- Active and historical alarm information.
- Correlations between alarm events.
- API recommendations.
- Relevant document guidance and citations.
- MCP tool discovery and execution trace.

The sample alarm dates are fixed. Select a date range that includes them when running the application.

## Running Tests

With the Alarm API simulator running and Gemini and Pinecone configured, run:

```powershell
python -m pytest tests -v
```

The test suite includes:

- API integration tests for asset search, metadata, alarms, recommendations, authentication, and filtering.
- End-to-end investigation tests combining MCP calls and document retrieval.
- Empty-result and historical-alarm scenarios.

Some end-to-end tests call external services. They require valid credentials, an indexed document corpus, and available Gemini and Pinecone services.

## Postman Collections

The supplied Postman collections can be used to exercise the Alarm API simulator and its request-chaining flows.

Examples include:

- Asset search → alarm summary → rationalization candidates.
- Active alarms → alarm details → priority score → recommendations.

Configure the collection variables for the local API URL, token, and relevant date range before running the requests.

## Docker

A Dockerfile and Docker Compose configuration are included. These configurations have **not been validated** on the development machine.

The Python virtual-environment setup described above is the tested local setup.

## Security

- Keep credentials in a local `.env` file.
- Do not commit API keys or tokens.
- The MCP server authenticates requests to the simulator using a bearer token.
- Retrieved document passages are treated as untrusted data in the answer-generation instructions.

## Known Limitations

- The Alarm Management API uses simulated data.
- The application depends on Gemini and Pinecone being available.
- Generated answers may vary between runs.
- Document guidance describes possible causes; correlations do not establish a root cause.
- Some tests depend on fixed sample alarm IDs and dates.
- Docker configuration has not yet been validated.