"""Minimal MCP server (Stage 1): a single echo tool."""

from mcp.server.fastmcp import FastMCP

# name is sent during the initialize handshake
mcp = FastMCP("knowledge-base")


@mcp.tool()
def echo(text: str) -> str:
    """Echo back the text you send."""
    return f"You said: {text}"


if __name__ == "__main__":
    mcp.run()  # stdio transport
