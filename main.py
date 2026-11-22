from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()

# In-memory "database": a plain list. It is reset every time the server restarts.
tasks = [
    {"id": 1, "title": "Read the CRUD assignment", "done": True},
    {"id": 2, "title": "Build the read endpoints", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": False},
]
next_id = 4  # ids are never reused, even after a delete


class TaskCreate(BaseModel):
    title: str


def error(status: int, message: str):
    return JSONResponse(status_code=status, content={"error": message})


def find_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


# FastAPI answers bad input with 422 and a long "detail" list by default.
# The assignment asks for 400 with a short JSON error, so we translate it here.
@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body") or "body"
    return error(400, f"Invalid {field}: {first['msg']}")


@app.get("/")
def root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/tasks")
def list_tasks():
    return tasks


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    task = find_task(task_id)
    if task is None:
        return error(404, f"Task {task_id} not found")
    return task


@app.post("/tasks", status_code=201)
def create_task(body: TaskCreate):
    global next_id
    title = body.title.strip()
    if not title:
        return error(400, "title must not be empty")
    task = {"id": next_id, "title": title, "done": False}
    next_id += 1
    tasks.append(task)
    return task
