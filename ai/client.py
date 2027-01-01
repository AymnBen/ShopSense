"""Adaptation des outils découverts par le client MCP de la partie 1 à LangChain."""

from contextlib import asynccontextmanager

from langchain_core.tools import StructuredTool
from backend.mcp_client import channel as mcp_channel


class Client:
    def __init__(self, connection):
        self.trace = connection.trace

        def adapt(name, meta):
            async def invoke(**arguments):
                return await connection.call(name, **arguments)

            return StructuredTool.from_function(
                coroutine=invoke,
                name=name,
                description=meta.description or name,
                args_schema=meta.inputSchema,
            )

        self.tools = {
            name: adapt(name, meta) for name, meta in connection.tools.items()
        }

    async def call(self, name, **arguments):
        if name not in self.tools:
            raise RuntimeError("Outil MCP indisponible.")
        return await self.tools[name].ainvoke(arguments)


@asynccontextmanager
async def channel(token):
    # Le backend garde la session hors des arguments transmis à LangChain.
    async with mcp_channel(token) as connection:
        yield Client(connection)
