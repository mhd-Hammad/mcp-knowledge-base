"""Minimal MCP server (Stage 1).

A single `echo` tool, just enough to see the MCP protocol run:
initialize -> tools/list -> tools/call.
"""

from mcp.server.fastmcp import FastMCP

# 1. Create the server. The name is what a host sees during the
#    `initialize` handshake ("who are you?").
mcp = FastMCP("knowledge-base")


# 2. Register a tool. The decorator turns this plain Python function
#    into an MCP tool. FastMCP reads:
#      - the function name  -> tool name ("echo")
#      - the docstring      -> tool description (the LLM reads this)
#      - the type hints      -> the input JSON Schema (text: str)
@mcp.tool()
def echo(text: str) -> str:
    """Echo back the text you send. A health-check / hello-world tool."""
    return f"You said: {text}"


# 3. Run the server on the stdio transport (the default).
#    This reads JSON-RPC messages from stdin, writes responses to stdout —
#    exactly how a host launches it as a subprocess.
if __name__ == "__main__":
    mcp.run()
