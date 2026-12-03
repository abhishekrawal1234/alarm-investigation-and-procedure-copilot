# MCP Tool Catalog

The Alarm Management MCP server provides tools that the copilot uses to retrieve data from the Alarm API simulator.

The copilot discovers the tools, calls them in sequence, and uses the returned data in the investigation report.

## Common Behavior

- Each tool accepts an optional `trace_id`, which is passed to the API.
- The MCP server sends `ALARM_API_TOKEN` as a bearer token when calling the API.
- API requests have a 10-second timeout.
- Connection, timeout, authentication, and HTTP errors are reported to the client.
- Failed API requests are not automatically retried.

---

## 1. `search_assets`

Searches for assets by name.

**API endpoint:** `GET /assets/search`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | Asset name or search text. |
| `limit` | integer | No | Maximum number of results. Default: `10`; range: `1–100`. |
| `unit` | string | No | Filter by unit. |
| `trace_id` | string | No | Investigation trace identifier. |

### Output schema

| Field | Type | Description |
|---|---|---|
| `results` | array | Matching assets. |
| `results[].asset_id` | string | Asset identifier. |
| `results[].name` | string | Asset name. |
| `results[].asset_type` | string | Type of asset. |
| `results[].site` | string | Site name. |
| `results[].unit` | string | Unit name. |
| `results[].related_assets` | array of strings | Related asset IDs. |

### Example input

```json
{
  "query": "Boiler Feed Pump 101",
  "limit": 10,
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "results": [
    {
      "asset_id": "PUMP-101",
      "name": "Boiler Feed Pump 101",
      "asset_type": "pump",
      "site": "EastRefinery",
      "unit": "Unit 2",
      "related_assets": ["MOTOR-101"]
    }
  ]
}
```

---

## 2. `get_asset_metadata`

Retrieves details and related assets for a given asset ID.

**API endpoint:** `GET /assets/{asset_id}/metadata`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `asset_id` | string | Yes | Asset identifier. |
| `trace_id` | string | No | Investigation trace identifier. |

### Output schema

| Field | Type | Description |
|---|---|---|
| `asset_id` | string | Asset identifier. |
| `name` | string | Asset name. |
| `asset_type` | string | Type of asset. |
| `site` | string | Site name. |
| `unit` | string | Unit name. |
| `related_assets` | array of strings | Related asset IDs. |

### Example input

```json
{
  "asset_id": "PUMP-101",
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "asset_id": "PUMP-101",
  "name": "Boiler Feed Pump 101",
  "asset_type": "pump",
  "site": "EastRefinery",
  "unit": "Unit 2",
  "related_assets": ["MOTOR-101"]
}
```

---

## 3. `get_alarms`

Retrieves alarms for an asset, with optional status, date, severity, and pagination filters.

**API endpoint:** `GET /alarms`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `asset_id` | string | Yes | Asset identifier. |
| `status` | string | No | Alarm status, such as `active`. |
| `page` | integer | No | Page number. Default: `1`; minimum: `1`. |
| `page_size` | integer | No | Results per page. Default: `50`; range: `1–200`. |
| `start_time` | string | No | Start of the time range. |
| `end_time` | string | No | End of the time range. |
| `min_severity` | string | No | Minimum severity: `low`, `medium`, `high`, or `critical`. |
| `trace_id` | string | No | Investigation trace identifier. |

### Output schema

| Field | Type | Description |
|---|---|---|
| `data` | array | Alarms returned for the requested page. |
| `data[].alarm_id` | string | Alarm identifier. |
| `data[].asset_id` | string | Associated asset identifier. |
| `data[].alarm_name` | string | Alarm name. |
| `data[].severity` | string | Alarm severity. |
| `data[].status` | string | Alarm status. |
| `data[].start_time` | string | Alarm start time. |
| `data[].acknowledged_at` | string or null | Acknowledgement time, if available. |
| `page` | integer | Current page. |
| `page_size` | integer | Requested page size. |
| `total` | integer | Total number of matching alarms. |

### Example input

```json
{
  "asset_id": "PUMP-101",
  "status": "active",
  "page": 1,
  "page_size": 50,
  "start_time": "2026-09-04T00:00:00Z",
  "end_time": "2026-12-03T23:59:59Z",
  "min_severity": "high",
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "data": [
    {
      "alarm_id": "ALARM-008",
      "asset_id": "PUMP-101",
      "alarm_name": "High vibration",
      "severity": "critical",
      "status": "active",
      "start_time": "2026-11-20T10:35:00Z",
      "acknowledged_at": "2026-11-20T10:40:00Z"
    },
    {
      "alarm_id": "ALARM-007",
      "asset_id": "PUMP-101",
      "alarm_name": "High bearing temperature",
      "severity": "high",
      "status": "active",
      "start_time": "2026-11-20T10:30:00Z",
      "acknowledged_at": "2026-11-20T10:40:00Z"
    }
  ],
  "page": 1,
  "page_size": 50,
  "total": 2
}
```

---

## 4. `get_alarm_summary`

Summarizes alarms for an asset over a selected time range.

**API endpoint:** `POST /alarms/summary`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `asset_id` | string | Yes | Asset identifier. |
| `start_time` | string | Yes | Start of the time range. |
| `end_time` | string | Yes | End of the time range. |
| `min_severity` | string | No | Minimum severity: `low`, `medium`, `high`, or `critical`. |
| `trace_id` | string | No | Investigation trace identifier. |

If `min_severity` is omitted, the current implementation summarizes high and critical alarms.

### Output schema

| Field | Type | Description |
|---|---|---|
| `groups` | array | Alarm summary grouped by alarm name. |
| `groups[].alarm_name` | string | Alarm name. |
| `groups[].alarm_count` | integer | Number of matching alarms. |
| `groups[].recurring_rate` | number | Recurring rate returned by the simulator. |
| `groups[].avg_ack_delay` | number | Average acknowledgement delay returned by the simulator. |
| `total_alarms` | integer | Total number of matching alarms. |

### Example input

```json
{
  "asset_id": "PUMP-101",
  "start_time": "2026-09-04T00:00:00Z",
  "end_time": "2026-12-03T23:59:59Z",
  "min_severity": "high",
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "groups": [
    {
      "alarm_name": "High bearing temperature",
      "alarm_count": 2,
      "recurring_rate": 0.5,
      "avg_ack_delay": 12.5
    },
    {
      "alarm_name": "High vibration",
      "alarm_count": 1,
      "recurring_rate": 0.0,
      "avg_ack_delay": 5.0
    }
  ],
  "total_alarms": 3
}
```

---

## 5. `correlate_alarms`

Finds alarm events that occurred close together.

**API endpoint:** `POST /alarms/correlation`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `asset_id` | string | Yes | Asset identifier. |
| `start_time` | string | Yes | Start of the time range. |
| `end_time` | string | Yes | End of the time range. |
| `lag_window_minutes` | integer | No | Maximum time difference. Default: `15`; minimum: `1`. |
| `min_severity` | string | No | Minimum severity: `low`, `medium`, `high`, or `critical`. |
| `trace_id` | string | No | Investigation trace identifier. |

If `min_severity` is omitted, the current implementation uses `medium`.

### Output schema

| Field | Type | Description |
|---|---|---|
| `correlation_method` | string | Method used for correlation. |
| `lag_window_minutes` | integer | Time window used to compare events. |
| `correlations` | array | Matching correlations. |
| `correlations[].alarm_names` | array of strings | Names of the correlated alarms. |
| `correlations[].support` | integer | Support count returned by the simulator. |
| `correlations[].event_pairs` | array | Matching event pairs. |
| `event_pairs[].alarm_ids` | array of strings | IDs of the alarm events. |
| `event_pairs[].time_difference_minutes` | number | Time difference between the events. |

### Example input

```json
{
  "asset_id": "PUMP-101",
  "start_time": "2026-09-04T00:00:00Z",
  "end_time": "2026-12-03T23:59:59Z",
  "lag_window_minutes": 15,
  "min_severity": "high",
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "correlation_method": "cooccurrence",
  "lag_window_minutes": 15,
  "correlations": [
    {
      "alarm_names": [
        "High bearing temperature",
        "High vibration"
      ],
      "support": 1,
      "event_pairs": [
        {
          "alarm_ids": ["ALARM-007", "ALARM-008"],
          "time_difference_minutes": 5.0
        }
      ]
    }
  ]
}
```

A correlation shows that events occurred close together; it does not prove that one caused the other.

---

## 6. `get_operator_recommendations`

Retrieves recommended actions and available context for an alarm.

**API endpoint:** `POST /recommendations/operator-actions`

### Input schema

| Field | Type | Required | Description |
|---|---|---|---|
| `alarm_id` | string | Yes | Alarm identifier. |
| `trace_id` | string | No | Investigation trace identifier. |

### Output schema

| Field | Type | Description |
|---|---|---|
| `alarm_id` | string | Alarm identifier. |
| `alarm_name` | string | Alarm name. |
| `recommendations` | array of strings | Suggested actions. |
| `asset_context` | object | Asset details, when returned. |
| `related_assets` | array of strings | Related asset IDs, when returned. |
| `historical_pattern` | object | Historical context, when returned. |
| `historical_pattern.matching_alarm_count` | integer | Number of matching alarms returned in the historical context. |

### Example input

```json
{
  "alarm_id": "ALARM-008",
  "trace_id": "investigation-example"
}
```

### Example output

```json
{
  "alarm_id": "ALARM-008",
  "alarm_name": "High vibration",
  "recommendations": [
    "Inspect the pump and motor for abnormal vibration."
  ],
  "asset_context": {
    "asset_id": "PUMP-101",
    "name": "Boiler Feed Pump 101",
    "asset_type": "pump",
    "site": "EastRefinery",
    "unit": "Unit 2",
    "related_assets": ["MOTOR-101"]
  },
  "related_assets": ["MOTOR-101"],
  "historical_pattern": {
    "matching_alarm_count": 2
  }
}
```

---

## Current Limitations

- `get_alarms` retrieves one page per call; it does not automatically retrieve every page.
- Failed API requests are not automatically retried.
- When no minimum severity is supplied, summary and correlation use different defaults.
- The API returns simulated data. Recommendations are for demonstration and should not replace approved operating procedures.