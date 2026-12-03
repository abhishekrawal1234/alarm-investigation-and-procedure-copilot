# API Integration

The copilot uses the Alarm Management API simulator to retrieve sample asset and alarm data. The investigation layer accesses the API through the MCP server.

## Connection

For local development, the simulator runs at:

```text
http://127.0.0.1:8000
```

The MCP server reads the API URL and token from the environment:

```env
ALARM_API_BASE_URL=http://127.0.0.1:8000
ALARM_API_TOKEN=your-local-token
```

The server sends the token as a bearer token with API requests.

## Simulator API Endpoints

The supplied Postman collection specifies 14 API endpoints and a health check.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Check whether the simulator is running. |
| `GET /assets/search` | Search for assets. |
| `GET /assets/{asset_id}/metadata` | Retrieve asset metadata. |
| `GET /alarms` | Retrieve alarms using filters and pagination. |
| `GET /alarms/{alarm_id}` | Retrieve an alarm by ID. |
| `POST /alarms/summary` | Summarize alarm data. |
| `POST /alarms/trends` | Analyze alarm trends. |
| `POST /alarms/correlation` | Correlate alarm events. |
| `POST /alarms/flood-analysis` | Analyze alarm floods. |
| `POST /alarms/rationalization-candidates` | Find potential rationalization candidates. |
| `POST /alarms/priority-score` | Calculate an alarm priority score. |
| `POST /recommendations/operator-actions` | Retrieve operator recommendations. |
| `POST /calculation-code/generate` | Generate a calculation. |
| `POST /calculation-code/execute` | Execute a generated calculation. |
| `GET /analytics/kpi-definitions` | Retrieve KPI definitions. |

## Copilot Investigation Flow

The copilot currently uses the following six API operations through MCP:

| Step | MCP tool | API operation |
|---|---|---|
| Find the asset | `search_assets` | `GET /assets/search` |
| Get asset details | `get_asset_metadata` | `GET /assets/{asset_id}/metadata` |
| Get active alarms | `get_alarms` | `GET /alarms` |
| Summarize alarm history | `get_alarm_summary` | `POST /alarms/summary` |
| Compare alarm times | `correlate_alarms` | `POST /alarms/correlation` |
| Get suggested actions | `get_operator_recommendations` | `POST /recommendations/operator-actions` |

The asset ID returned by the search is used in later calls. Alarm IDs returned by the alarm request are used to retrieve recommendations.

## Error Handling

The MCP server uses a 10-second timeout for API requests. It reports connection errors, timeouts, authentication failures, and other HTTP errors to the client.

## Traceability

The copilot creates a trace ID for an investigation. The MCP server passes it to the API in the `trace_id` header.

The Streamlit interface displays MCP tool-call arguments and results for inspection.

## API Testing

The simulator was tested using the supplied Postman collections and automated integration tests.

Postman chains tested include:

- Asset search → alarm summary → rationalization candidates.
- Active alarms → alarm details → priority score → recommendations.

The automated integration test also checks that an asset ID and alarm ID returned by one request can be used in subsequent requests.

Run the tests from the project root:

```powershell
python -m pytest tests -v
```

The full list above reflects the supplied Postman specification. Not every endpoint has been individually verified in the documented test runs.

## Limitations

- The API contains simulated data.
- `get_alarms` retrieves one page per call.
- The MCP server does not currently retry failed API requests.