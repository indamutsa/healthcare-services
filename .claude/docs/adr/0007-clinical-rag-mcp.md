# Streamable HTTP for clinical MCP tools

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

The trial agent and local MCP clients need access to the same SQL and retrieval functions.

## Decision

Expose the shared tools on the clinical MCP service over Streamable HTTP. Use a configured bearer token and reject browser Origin headers. Allow the graph to load the MCP tools when configured and use local functions otherwise.

## Consequences

External clients reuse the guarded tools. The client and server need the same token. Keep the token out of settings, and verify that the MCP and in-process paths enforce the same data boundaries.

## Evidence

[MCP server](../../../applications/clinical-rag/app/mcp_server.py), [tool implementations](../../../applications/clinical-rag/app/mcp_tools.py), [project MCP configuration](../../../.mcp.json).
