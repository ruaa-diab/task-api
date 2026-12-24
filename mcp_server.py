"""An MCP server for the Task API, so an AI app can work with my tasks.

It talks to the API over HTTP and never touches the database, so the API's own
checks still apply. There's no delete tool on purpose: a wrong guess by a model
shouldn't be able to remove anything.
"""
import os

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

API = httpx.Client(base_url=os.environ.get("TASK_API_URL", "http://localhost:8000"), timeout=10)

mcp = MCPServer("task-api")


def call(method: str, path: str, **options):
    response = API.request(method, path, **options)
    data = response.json()
    if response.is_error:
        raise ToolError(data["error"])  # the model sees this message and can correct itself
    return data


# ---------- Tools: actions the model can choose to run ----------

@mcp.tool()
def list_tasks(done: bool | None = None, search: str | None = None) -> list[dict]:
    """List tasks. Set done to see only finished (true) or open (false) ones,
    and search to match part of the title."""
    filters = {"done": done, "search": search}
    return call("GET", "/tasks", params={k: v for k, v in filters.items() if v is not None})


@mcp.tool()
def add_task(title: str) -> dict:
    """Add a new task. It starts as not done."""
    return call("POST", "/tasks", json={"title": title})


@mcp.tool()
def set_done(task_id: int, done: bool = True) -> dict:
    """Mark a task as done, or not done. Use list_tasks first to find its id."""
    return call("PUT", f"/tasks/{task_id}", json={"done": done})


# ---------- Resource: data the app can read as background ----------

@mcp.resource("tasks://stats")
def stats() -> dict:
    """How many tasks there are, and how many are done and open."""
    return call("GET", "/stats")


# ---------- Prompt: a template the user picks ----------

@mcp.prompt()
def plan_my_day(hours: str) -> str:
    """Pick what to work on today from the open tasks."""
    return (f"I have {hours} hours today. Look at my open tasks, pick the ones that fit, "
            "and put them in order. Ask me before you change anything.")


if __name__ == "__main__":
    mcp.run()
