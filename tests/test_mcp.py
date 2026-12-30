import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_mcp_tools_over_stdio(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "devteam.mcp_server"],
        env={"DEMO_MODE": "true", "DATABASE_URL": f"sqlite:///{tmp_path / 'm.db'}",
             "PATH": "/usr/bin:/bin"},
    )  # fmt: skip

    async def go():
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            req = {"requirement": "Build an inventory management system"}
            res = await s.call_tool("submit_requirement", req)
            return names, json.loads(res.content[0].text)

    names, out = asyncio.run(go())
    assert not names & {"approve_plan", "approve", "publish"}
    assert {"submit_requirement", "get_run_status", "read_file"} <= names
    assert out["run_id"] == 1
