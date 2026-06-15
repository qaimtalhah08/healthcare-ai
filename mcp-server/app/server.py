"""
MCP server entry point.

Imports the FastMCP app (with all tools registered in tools.py) and runs it
over streamable HTTP. The backend agent connects to:

    http://mcp-server:9000/mcp
"""

from app.tools import mcp

# Bind to all interfaces inside the container, on the port the backend expects.
mcp.settings.host = "0.0.0.0"
mcp.settings.port = 9000

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
