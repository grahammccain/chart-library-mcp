"""Remote-bridge regressions. No network: the session opener is monkeypatched."""
import asyncio
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.shared.memory import (
    create_client_server_memory_streams,
    create_connected_server_and_client_session,
)
from mcp.types import CallToolResult, ImageContent, TextContent, Tool, ToolAnnotations
import anyio

import mcp_server


_SCHEMA_A = {
    "type": "object",
    "properties": {
        "symbol": {"type": "string", "title": "Symbol"},
        "as_of": {
            "anyOf": [{"type": "string"}, {"type": "null"}],
            "default": None,
            "title": "As Of",
        },
    },
    "required": ["symbol"],
    "title": "get_company_fileArguments",
}
_SCHEMA_B = {
    "type": "object",
    "properties": {
        "symbol": {"type": "string"},
        "date": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
    },
    "required": ["symbol"],
    "title": "market_stateArguments",
}

REMOTE_TOOLS = [
    Tool(
        name="get_company_file",
        title="Company file",
        description="One covered company's file.\nKeep facts and bands separate.",
        inputSchema=_SCHEMA_A,
        outputSchema={
            "type": "object",
            "properties": {"result": {"type": "string"}},
            "required": ["result"],
        },
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    ),
    Tool(
        name="market_state",
        title="Market state",
        description="Completed-session state and historical analogs.",
        inputSchema=_SCHEMA_B,
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    ),
]


def _install(monkeypatch, opener):
    monkeypatch.setattr(mcp_server, "open_remote_session", opener)
    bridge = mcp_server.RemoteBridge()
    monkeypatch.setattr(mcp_server, "_bridge", bridge)
    mcp_server.bridge_server._tool_cache.clear()
    mcp_server.bridge_server.instructions = None
    return bridge


def _opener(session, seen=None):
    @asynccontextmanager
    async def open_remote_session(url):
        if seen is not None:
            seen.append(url)
        yield session
    return open_remote_session


class _Passthrough:
    instructions = "REMOTE INSTRUCTIONS"

    def __init__(self):
        self.seen = None

    async def list_tools(self):
        return type("Page", (), {"tools": list(REMOTE_TOOLS), "nextCursor": None})()

    async def call_tool(self, name, arguments):
        self.seen = (name, arguments)
        return CallToolResult(
            content=[
                TextContent(type="text", text="hello"),
                ImageContent(type="image", data="aGVsbG8=", mimeType="image/png"),
            ],
            structuredContent={"result": "hello", "kept": True},
            isError=True,
        )


def test_headers_have_user_agent_and_no_authorization():
    headers = mcp_server.bridge_http_headers()
    assert headers == {"User-Agent": "chartlibrary-mcp/6.4.0"}
    assert not any(key.lower() == "authorization" for key in headers)


def test_remote_url_default_and_override(monkeypatch):
    monkeypatch.delenv("CHART_LIBRARY_MCP_URL", raising=False)
    assert mcp_server.remote_mcp_url() == "https://chartlibrary.io/mcp"
    monkeypatch.setenv("CHART_LIBRARY_MCP_URL", "  ")
    assert mcp_server.remote_mcp_url() == "https://chartlibrary.io/mcp"
    monkeypatch.setenv("CHART_LIBRARY_MCP_URL", "https://example.test/mcp")
    assert mcp_server.remote_mcp_url() == "https://example.test/mcp"


def test_rest_mode_iff_key_or_mode(monkeypatch):
    monkeypatch.delenv("CHART_LIBRARY_API_KEY", raising=False)
    monkeypatch.delenv("CHART_LIBRARY_MODE", raising=False)
    monkeypatch.delenv("CHART_LIBRARY_MCP_PROFILE", raising=False)
    assert mcp_server.use_rest_mode() is False

    monkeypatch.setenv("CHART_LIBRARY_API_KEY", "")
    assert mcp_server.use_rest_mode() is False

    monkeypatch.setenv("CHART_LIBRARY_API_KEY", "invited-key")
    assert mcp_server.use_rest_mode() is True
    monkeypatch.setenv("CHART_LIBRARY_MODE", "bridge")
    assert mcp_server.use_rest_mode() is True

    monkeypatch.delenv("CHART_LIBRARY_API_KEY")
    monkeypatch.setenv("CHART_LIBRARY_MODE", "bridge")
    assert mcp_server.use_rest_mode() is False
    monkeypatch.setenv("CHART_LIBRARY_MODE", "rest")
    assert mcp_server.use_rest_mode() is True
    monkeypatch.setenv("CHART_LIBRARY_MODE", "  REST ")
    assert mcp_server.use_rest_mode() is True

    monkeypatch.setenv("CHART_LIBRARY_MODE", "public")
    monkeypatch.setenv("CHART_LIBRARY_MCP_PROFILE", "advanced")
    assert mcp_server.use_rest_mode() is False


def test_rest_profile_menu_unchanged(monkeypatch):
    monkeypatch.delenv("CHART_LIBRARY_MCP_PROFILE", raising=False)
    names = [tool.name for tool in asyncio.run(mcp_server._list_visible_tools())]
    assert names == [
        "market_state", "daily_note", "research_quality", "search_research", "read_research",
    ]
    monkeypatch.setenv("CHART_LIBRARY_MCP_PROFILE", "advanced")
    advanced = [tool.name for tool in asyncio.run(mcp_server._list_visible_tools())]
    assert "pull_comps" in advanced
    assert "market_state" in advanced
    assert "micro_comps" not in advanced


def test_list_and_call_passthrough(monkeypatch):
    monkeypatch.setenv("CHART_LIBRARY_MCP_PROFILE", "advanced")
    monkeypatch.delenv("CHART_LIBRARY_API_KEY", raising=False)
    monkeypatch.delenv("CHART_LIBRARY_MODE", raising=False)
    monkeypatch.delenv("CHART_LIBRARY_MCP_URL", raising=False)
    remote = _Passthrough()
    seen = []
    _install(monkeypatch, _opener(remote, seen))

    async def run():
        async with create_connected_server_and_client_session(mcp_server.bridge_server) as session:
            listed = await session.list_tools()
            result = await session.call_tool(
                "get_company_file", {"symbol": "AAPL", "limit": 2},
            )
            return listed, result

    listed, result = asyncio.run(run())
    assert [(tool.name, tool.inputSchema) for tool in listed.tools] == [
        (tool.name, tool.inputSchema) for tool in REMOTE_TOOLS
    ]
    assert [tool.description for tool in listed.tools] == [tool.description for tool in REMOTE_TOOLS]
    assert [tool.title for tool in listed.tools] == [tool.title for tool in REMOTE_TOOLS]
    assert listed.tools[0].annotations.readOnlyHint is True
    assert listed.tools[0].annotations.destructiveHint is False
    assert listed.tools[0].outputSchema == REMOTE_TOOLS[0].outputSchema
    assert "pull_comps" not in [tool.name for tool in listed.tools]
    assert remote.seen == ("get_company_file", {"symbol": "AAPL", "limit": 2})
    assert result.isError is True
    assert result.structuredContent == {"result": "hello", "kept": True}
    assert [(block.type, getattr(block, "text", None), getattr(block, "data", None), getattr(block, "mimeType", None))
            for block in result.content] == [
        ("text", "hello", None, None),
        ("image", None, "aGVsbG8=", "image/png"),
    ]
    assert seen == ["https://chartlibrary.io/mcp"] or seen == [
        "https://chartlibrary.io/mcp", "https://chartlibrary.io/mcp",
    ]


def test_unreachable_remote_lists_empty_and_call_is_clean(monkeypatch):
    monkeypatch.setenv("CHART_LIBRARY_MCP_URL", "https://example.test/mcp")
    seen = []

    @asynccontextmanager
    async def opener(url):
        seen.append(url)
        raise OSError("Traceback (most recent call last):\n  File \"secret.py\", line 1\nsecret-stack")
        yield None

    _install(monkeypatch, opener)

    async def run():
        async with create_connected_server_and_client_session(mcp_server.bridge_server) as session:
            listed = await session.list_tools()
            result = await session.call_tool("market_state", {"symbol": "AAPL"})
            return listed, result

    listed, result = asyncio.run(run())
    assert listed.tools == []
    assert result.isError is True
    text = "".join(block.text for block in result.content if block.type == "text")
    assert text == "Chart Library remote MCP endpoint was unreachable: https://example.test/mcp"
    assert "secret-stack" not in text
    assert "Traceback" not in text
    assert seen
    assert set(seen) == {"https://example.test/mcp"}


def test_reconnects_once_after_dropped_session(monkeypatch):
    state = {"opens": 0, "calls": 0}

    class Session:
        instructions = "remote-instructions"

        async def list_tools(self):
            return type("Page", (), {"tools": list(REMOTE_TOOLS), "nextCursor": None})()

        async def call_tool(self, name, arguments):
            state["calls"] += 1
            if state["calls"] == 1:
                raise ConnectionError("dropped")
            return CallToolResult(
                content=[TextContent(type="text", text="recovered")],
                structuredContent={"result": "recovered"},  # the live server always sends this for schema'd tools
                isError=False,
            )

    @asynccontextmanager
    async def opener(url):
        state["opens"] += 1
        yield Session()

    _install(monkeypatch, opener)

    async def run():
        async with create_connected_server_and_client_session(mcp_server.bridge_server) as session:
            return await session.call_tool("get_company_file", {"symbol": "AAPL"})

    result = asyncio.run(run())
    # per-call sessions: the dropped call, its retry, plus any list_tools session the client opens
    assert state["calls"] == 2 and state["opens"] >= 2
    assert result.isError is False
    assert result.content[0].text == "recovered"


def test_second_drop_stays_a_clean_error(monkeypatch):
    monkeypatch.delenv("CHART_LIBRARY_MCP_URL", raising=False)
    state = {"opens": 0}

    class Session:
        instructions = "remote-instructions"

        async def list_tools(self):
            raise ConnectionError("Traceback (most recent call last): secret-stack")

        async def call_tool(self, name, arguments):
            raise ConnectionError("Traceback (most recent call last): secret-stack")

    @asynccontextmanager
    async def opener(url):
        state["opens"] += 1
        yield Session()

    _install(monkeypatch, opener)

    async def run():
        async with create_connected_server_and_client_session(mcp_server.bridge_server) as session:
            listed = await session.list_tools()
            result = await session.call_tool("market_state", {"symbol": "AAPL"})
            return listed, result

    listed, result = asyncio.run(run())
    assert listed.tools == []
    text = "".join(block.text for block in result.content if block.type == "text")
    assert result.isError is True
    assert text == "Chart Library remote MCP endpoint was unreachable: https://chartlibrary.io/mcp"
    assert "secret-stack" not in text
    assert "Traceback" not in text
    # One list and one call each open, and a dropped session reconnects once.
    # The call handler may refresh tools/list first, so the cap is per attempt.
    assert 2 <= state["opens"] <= 6


def test_instructions_come_from_the_remote(monkeypatch):
    class Session:
        instructions = "REMOTE INSTRUCTIONS"

        async def list_tools(self):
            return type("Page", (), {"tools": [], "nextCursor": None})()

        async def call_tool(self, name, arguments):
            raise AssertionError(name)

    _install(monkeypatch, _opener(Session()))

    async def run():
        await mcp_server.prepare_bridge_server()
        async with create_client_server_memory_streams() as (client_streams, server_streams):
            async with anyio.create_task_group() as tg:
                tg.start_soon(
                    mcp_server.bridge_server.run,
                    server_streams[0],
                    server_streams[1],
                    mcp_server.bridge_server.create_initialization_options(),
                )
                try:
                    async with ClientSession(client_streams[0], client_streams[1]) as session:
                        initialized = await session.initialize()
                        return initialized.instructions
                finally:
                    tg.cancel_scope.cancel()

    assert asyncio.run(run()) == "REMOTE INSTRUCTIONS"
