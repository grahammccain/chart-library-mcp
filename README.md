# Chart Library MCP
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-grahammccain-chart-library-mcp-7d942c3e/badge.svg)](https://www.tensorblock.co/mcp/servers/github-grahammccain-chart-library-mcp-7d942c3e)

<!-- mcp-name: io.github.grahammccain/chart-library -->

Market memory for AI, with published research for agents and people.

Version 6.4.0 bridges a local stdio client to the public remote MCP server
(15 read-only tools, no API key). Legacy REST mode, selected with an invited
key or `CHART_LIBRARY_MODE=rest`, still marks failed public tool calls as MCP
errors and preserves their structured recovery details.

## Five read-only tools

| Tool | Input | Result |
| --- | --- | --- |
| `market_state` | Symbol; optional date | Completed-session state, historical analogs, outcome ranges, transition memory and tape |
| `daily_note` | Optional date | Published daily research, selection rule and settled-note tally |
| `research_quality` | None | Published calibration receipt, dated sample and qualifications |
| `search_research` | Query; optional kind, limit and offset | Relevant publications, IDs, findings, sample receipts, limitations and versions |
| `read_research` | Research ID; optional section, offset and version | Overview or an exact source document, with pagination and hashes |

Market-state requests need no preliminary search or cohort handle. For published
research, search for an ID, then read its evidence.

Example question: “Read AAPL's latest completed-session state. Report the
historical analog ranges, sample sizes, session date and limitations.”

Omitting date uses the latest built/published session, not a real-time quote.
Dates use YYYY-MM-DD. Missing or thin evidence stays missing or thin.

## Connect

Use the remote endpoint directly: **https://chartlibrary.io/mcp** (Streamable HTTP, no key,
no authentication). Any MCP client that accepts a server URL can connect directly.

From version 6.4.0 the local package bridges to that same remote server by default
(6.3.x and earlier call the REST API, which needs an invited key). Install or upgrade it:

```sh
python -m pip install --upgrade chartlibrary-mcp
```

Then use the equivalent of this configuration in your MCP client:

```json
{
  "mcpServers": {
    "chartlibrary": {
      "command": "chartlibrary-mcp"
    }
  }
}
```

No API key is required. On startup the package connects to `https://chartlibrary.io/mcp`
(override with `CHART_LIBRARY_MCP_URL`) and forwards `tools/list` and `tools/call`.
It sends `User-Agent: chartlibrary-mcp/6.4.0` and no Authorization header.
The bridge exposes the remote server's 15 read-only tools, including the five above.

Legacy REST mode is only for an invited key or an explicit opt-in: set
`CHART_LIBRARY_API_KEY`, or set `CHART_LIBRARY_MODE=rest`. In that mode the key
is forwarded as a Bearer token when set, and an empty key does not send an
Authorization header. `CHART_LIBRARY_API_URL` can select your own compatible
REST endpoint; only point it at a server you trust with that key.
`CHART_LIBRARY_MCP_PROFILE=advanced` changes the REST discovery menu only.

Python 3.10+ is required. The bridge uses the MCP Python client
(`mcp>=1.28.1,<2.0.0`). MCP 2.x is a separate migration.

## Try it on Glama

Chart Library is listed on Glama as an
[MCP connector](https://glama.ai/mcp/connectors/io.github.grahammccain/chart-library)
and as an [MCP server](https://glama.ai/mcp/servers/@grahammccain/chart-library-mcp).
There you can browse the tools, check the quality score, and try the server online
with the [MCP Inspector](https://glama.ai/mcp/inspector) before connecting your own client.

[![Chart Library MCP connector](https://glama.ai/mcp/connectors/io.github.grahammccain/chart-library/badges/score.svg)](https://glama.ai/mcp/connectors/io.github.grahammccain/chart-library)

## REST

The REST endpoints (`/api/v1/...`) are currently limited to invited keys. Agents
should use the MCP endpoint, which exposes the same read-only research.

## Research workflow

```python
search_research(query="IONQ noon", kind="casebook")
read_research(research_id="casebook:ionq-noon", section="article",
              version="FULL_VERSION_FROM_SEARCH")
```

Replace FULL_VERSION_FROM_SEARCH with the full 64-character version from the chosen
search result. Updated servers supply documents[section].read_arguments directly;
copy those into the tool and follow content.next_read until null. With earlier
servers, pass the returned version and next_offset explicitly. Omitting the optional
version reads the current publication without checking it against earlier responses.
A changed version returns an error explaining how to restart from the current
overview; the client does not retry automatically.

Search summaries are discovery metadata, not a source read. Read available guides
and relevant limiting findings before making claims. Keyword search ranks document
relevance, not market similarity or evidence strength. A partial result means a publication source was unavailable.
Withdrawn articles cannot be read. Publication dates and market cutoffs differ; the
noon IONQ case must not be merged with completed-session state analogs.

The same examples are available through the MCP tools: `search_research("IONQ")`, then
`read_research` on the returned ID.

## Read the evidence accurately

- Preserve dates, sample sizes, informative receipts, warnings and provenance.
- State-packet excess returns are percentage-point observations relative to a
  date-matched liquid-stock baseline. Each horizon has its own observed n.
- Raw historical percentiles are not automatically calibrated forecasts.
- `research_quality` audits only the method and population its receipt names.
  Do not transfer its coverage percentage to every market state or all research.
- Daily research has its own selection rule and settled-note tally.
- Historical frequencies are not recommendations to buy or sell.

Research access is free. Service limits and underlying data terms still apply.
Honor HTTP 429 and retry guidance; do not assume unlimited throughput.

## Existing integrations

Existing tool names stay registered and callable, including `pull_comps`,
`search`, `state_packet`, and the cohort inspection tools. To discover the
extended menu in a local client, set `CHART_LIBRARY_MCP_PROFILE=advanced`.
This changes discovery, not authorization or access to private research.
That profile applies only in legacy REST mode.

The public menu does not expose private fund operations or every experimental
state-memory method. Legacy examples in `examples/` use the advanced interface.

## Build with us

For a custom integration, a larger study, or a product built on the memory,
contact **Graham McCain — [graham@chartlibrary.io](mailto:graham@chartlibrary.io)**.

[Morning issue](https://chartlibrary.io/newsletter) ·
[For agents (llms.txt)](https://chartlibrary.io/llms.txt) ·
[Terms](https://chartlibrary.io/terms) ·
[Privacy](https://chartlibrary.io/privacy)

## Local verification

```sh
python -m pytest test_vendor_import.py
```

The import smoke runs without an API key and without application `services/`
or `db/` packages. No package or registry publication is performed by tests.
