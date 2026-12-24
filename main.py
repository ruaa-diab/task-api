from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field, StrictBool

import auth
import cache
import database

app = FastAPI(
    docs_url=None,  # /docs is defined below so it can load the pink theme
    title="Task API",
    version="1.0",
    description="A small to-do list API with full CRUD, stored in a database. "
    "Tasks survive a server restart. Accounts and login use Supabase Auth.",
)

database.init_db()  # creates the table and the example tasks on the first run
auth.check_connection()


# ---------- Models (these also generate the Swagger UI schemas) ----------

class Task(BaseModel):
    id: int = Field(examples=[1])
    title: str = Field(examples=["Buy milk"])
    done: bool = Field(examples=[False])


class TaskCreate(BaseModel):
    title: str = Field(examples=["Buy milk"], description="Required, must not be empty")


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, examples=["Buy oat milk"])
    done: Optional[StrictBool] = Field(default=None, examples=[True])


class ErrorMessage(BaseModel):
    error: str = Field(examples=["Task 99 not found"])


def error_doc(description: str, example: str):
    return {"model": ErrorMessage, "description": description,
            "content": {"application/json": {"example": {"error": example}}}}


NOT_FOUND = {404: error_doc("No task with this id", "Task 99 not found")}
BAD_REQUEST = {400: error_doc("Invalid or missing input", "title must not be empty")}


# ---------- Helpers ----------

def error(status: int, message: str):
    return JSONResponse(status_code=status, content={"error": message})


# FastAPI answers bad input with 422 and a long "detail" list by default.
# The assignment asks for 400 with a short JSON error, so we translate it here.
@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    if first["type"] == "json_invalid":
        return error(400, "Request body must be valid JSON")
    parts = [str(p) for p in first["loc"] if p not in ("body", "path", "query")]
    field = ".".join(parts) or "body"
    return error(400, f"Invalid {field}: {first['msg']}")


# database.py turns its own library's errors into these two, so this file doesn't
# need to know which database is behind it.
@app.exception_handler(database.Unavailable)
def database_unavailable(request: Request, exc: database.Unavailable):
    return error(503, "Database is busy, try again in a moment")


@app.exception_handler(database.InvalidValue)
def value_not_storable(request: Request, exc: database.InvalidValue):
    return error(400, "The request contains characters that can't be stored")


@app.exception_handler(auth.AuthFailure)
def auth_failure(request: Request, exc: auth.AuthFailure):
    return error(exc.status, exc.message)


# ---------- Endpoints ----------

app.include_router(auth.router)


@app.get("/", summary="Describe the API")
def root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks", "/stats", "/reset", "/health", "/ready",
                          "/auth/signup", "/auth/login", "/auth/logout", "/public/info",
                          "/protected/profile", "/protected/dashboard"]}


@app.get("/health", summary="Check that the server is alive")
def health():
    return {"status": "ok"}


@app.get("/ready", summary="Check that Postgres and Redis answer")
def ready():
    services = {"postgres": database.ping(), "redis": cache.ping()}
    status = 200 if all(services.values()) else 503
    return JSONResponse(status_code=status, content={k: "ok" if up else "down" for k, up in services.items()})


@app.get("/tasks", response_model=list[Task], responses=BAD_REQUEST,
         summary="List tasks, with optional filter, search, sorting and pagination")
def list_tasks(
    done: Optional[bool] = Query(None, description="Only finished (true) or open (false) tasks"),
    search: Optional[str] = Query(None, description="Case-insensitive text inside the title"),
    limit: Optional[int] = Query(None, ge=1, description="Max number of tasks to return"),
    offset: int = Query(0, ge=0, description="How many tasks to skip first"),
    sort: Literal["id", "title"] = Query("id", description="Order by id or alphabetically by title"),
):
    return database.list_tasks(done, search, limit, offset, sort)


@app.get("/stats", summary="Count total, finished and open tasks")
def stats():
    return database.stats()


@app.post("/reset", response_model=list[Task], summary="Restore the 3 example tasks")
def reset():
    return database.reset()


@app.get("/tasks/{task_id}", response_model=Task, responses=NOT_FOUND,
         summary="Get one task by id")
def get_task(task_id: int):
    task = database.get_task(task_id)
    if task is None:
        return error(404, f"Task {task_id} not found")
    return task


@app.post("/tasks", status_code=201, response_model=Task, responses=BAD_REQUEST,
          summary="Create a task (done starts as false)")
def create_task(body: TaskCreate):
    title = body.title.strip()
    if not title:
        return error(400, "title must not be empty")
    return database.create_task(title)


@app.put("/tasks/{task_id}", response_model=Task, responses={**BAD_REQUEST, **NOT_FOUND},
         summary="Update a task's title and/or done")
def update_task(task_id: int, body: TaskUpdate):
    if database.get_task(task_id) is None:
        return error(404, f"Task {task_id} not found")
    if body.title is None and body.done is None:
        return error(400, "Send at least one of: title, done")
    title = body.title
    if title is not None:
        title = title.strip()
        if not title:
            return error(400, "title must not be empty")
    task = database.update_task(task_id, title, body.done)
    if task is None:  # someone deleted it between the check and the update
        return error(404, f"Task {task_id} not found")
    return task


@app.delete("/tasks/{task_id}", status_code=204, responses=NOT_FOUND,
            summary="Delete a task")
def delete_task(task_id: int):
    if not database.delete_task(task_id):
        return error(404, f"Task {task_id} not found")
    return Response(status_code=204)


# FastAPI documents a 422 response on every endpoint by default, but this API
# returns 400 instead (see validation_error above). Remove 422 so the docs are honest.
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version,
                         description=app.description, routes=app.routes)
    for path in schema["paths"].values():
        for operation in path.values():
            operation["responses"].pop("422", None)
    for name in ("HTTPValidationError", "ValidationError"):
        schema.get("components", {}).get("schemas", {}).pop(name, None)
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi


THEME_CSS = (Path(__file__).parent / "swagger_theme.css").read_text()


@app.get("/docs", include_in_schema=False)
def docs():
    page = get_swagger_ui_html(openapi_url=app.openapi_url, title="Task API docs")
    html = page.body.decode().replace("</head>", f"<style>{THEME_CSS}</style></head>")
    return HTMLResponse(html)
