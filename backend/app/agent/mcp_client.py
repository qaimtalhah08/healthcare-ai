"""
MCP client — bridges the agent to the MCP server (tools layer).

The MCP server exposes the real actions (book_slot, create_ticket,
get_patient, ...). This module connects to it and returns those tools in a
form the LangGraph agent can call directly.

Why a separate tools layer?
  - The agent never touches the database itself; it only calls tools.
  - The MCP server re-checks authorization on every call (defence in depth).
"""

from langchain_mcp_adapters.client import MultiServerMCPClient

from app.config import settings

# Client configured to talk to our MCP server over streamable HTTP.
mcp_client = MultiServerMCPClient(
    {
        "healthcare": {
            "url": f"{settings.MCP_SERVER_URL}/mcp",
            "transport": "streamable_http",
        }
    }
)


async def get_mcp_tools():
    """
    Fetch the MCP server's tools as LangChain tools.

    Called once when the agent graph is built; the returned tools are then
    bound to the LLM so it can invoke them.
    """
    return await mcp_client.get_tools()
