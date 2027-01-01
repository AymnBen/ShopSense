"""Client MCP des routes REST. Lancé dans la session authentifiée courante."""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from backend.db import DATA, ROOT


class Client:
    def __init__(self, session, tools):
        self.session = session
        self.tools = {tool.name: tool for tool in tools}
        self.trace = []

    async def call(self, name, **params):
        if name not in self.tools:
            raise RuntimeError("Outil MCP indisponible.")
        response = await self.session.call_tool(name, params)
        if response.isError:
            raise ValueError("Paramètres invalides pour " + name)
        payload = response.structuredContent or json.loads(response.content[0].text)
        if "error" in payload:
            raise ValueError(payload["error"])
        result = payload["data"]
        if isinstance(result, list):
            summary = f"{len(result)} résultat(s)"
        elif "total" in result:
            summary = f"{result['total']} MAD"
        else:
            summary = f"{result['id']} · {result['status']}"
        self.trace.append({"name": name, "result": summary})
        return result


@asynccontextmanager
async def channel(token):
    # La session reste hors des arguments des outils. Le processus est arrêté
    # après la requête et n'est jamais partagé entre deux utilisateurs.
    params = StdioServerParameters(
        command=os.getenv("MCP_PYTHON") or sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(ROOT),
        env={"SHOP_SESSION": token, "SHOP_DATA": str(DATA), "PYTHONUTF8": "1"},
    )
    failure = None
    try:
        async with asyncio.timeout(30), stdio_client(params) as streams, ClientSession(
            *streams
        ) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            # Préserver les erreurs métier hors du groupe de tâches du SDK.
            client = Client(session, tools)
            try:
                yield client
            except (ValueError, RuntimeError) as exc:
                failure = exc
    except Exception as exc:
        raise RuntimeError(
            "Serveur MCP indisponible. Vérifiez vos commandes avant de réessayer."
        ) from exc
    if failure:
        raise failure
