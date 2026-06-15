"""
FastAPI application — wires the whole backend together.

On startup it:
  1. opens the LangGraph Postgres checkpointer (persistent agent state),
  2. fetches the tools from the MCP server,
  3. builds the agent graph and stores it on app.state.agent.

Routers (chat, bookings, tickets) are mounted, CORS is enabled for the
frontend, and a /health endpoint is exposed.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agent.graph import build_graph
from app.agent.mcp_client import get_mcp_tools
from app.config import settings
from app.db import close_pool
from app.observability import setup_observability
from app.routers import bookings, chat, doctors, patients, profile, tickets

logging.basicConfig(level=settings.LOG_LEVEL.upper())
logger = logging.getLogger("healthcare")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Keep the checkpointer connection open for the whole app lifetime.
    async with AsyncPostgresSaver.from_conn_string(settings.DATABASE_URL) as checkpointer:
        await checkpointer.setup()   # creates checkpoint tables if missing (idempotent)

        try:
            tools = await get_mcp_tools()
            logger.info("Loaded %d MCP tools", len(tools))
        except Exception as exc:  # MCP server not ready yet — start without tools
            logger.warning("Could not load MCP tools at startup: %s", exc)
            tools = []

        app.state.agent = build_graph(tools, checkpointer)
        logger.info("Agent ready")
        yield

    close_pool()
    logger.info("Shutdown complete")


app = FastAPI(
    title="Healthcare AI Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow the Next.js frontend to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus /metrics + OpenTelemetry tracing.
setup_observability(app)

# Mount routers.
app.include_router(chat.router)
app.include_router(bookings.router)
app.include_router(tickets.router)
app.include_router(profile.router)
app.include_router(patients.router)
app.include_router(doctors.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
