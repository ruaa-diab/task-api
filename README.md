# Task API

A small to-do list REST API built with **Python** and **FastAPI**. It supports full CRUD (create, read, update, delete) on tasks stored in an in-memory list, returns proper HTTP status codes with JSON error messages, and documents itself with Swagger UI.

Built for the FlyRank AI Internship, Backend AI Engineering track (W2 · A1, *Build your first CRUD API*).

![Swagger UI overview](docs/swagger-overview.png)

## Run it

You need Python 3.10 or newer.

```bash
git clone https://github.com/ruaa-diab/task-api.git
cd task-api
python -m venv venv
# Windows:      venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install -r requirements.txt
```

Then start the server with one command:

```bash
uvicorn main:app --reload
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

## Endpoints

| Method | Path | What it does | Success | Errors |
|---|---|---|---|---|
| GET | `/` | Describes the API | 200 | |
| GET | `/health` | Checks the server is alive | 200 | |
| GET | `/tasks` | Lists tasks (optional filter, search, pagination) | 200 | 400 bad query |
| GET | `/tasks/{id}` | Gets one task | 200 | 404 unknown id |
| POST | `/tasks` | Creates a task, `done` starts as `false` | 201 | 400 missing/empty title |
| PUT | `/tasks/{id}` | Updates `title` and/or `done` | 200 | 400 invalid body, 404 unknown id |
| DELETE | `/tasks/{id}` | Deletes a task (empty body) | 204 | 404 unknown id |
| GET | `/stats` | Counts total, done and open tasks | 200 | |
| POST | `/reset` | Restores the 3 example tasks | 200 | |

A task looks like this:

```json
{ "id": 1, "title": "Buy milk", "done": false }
```

Every error is JSON with one `error` field, for example `{ "error": "Task 99 not found" }`.

### Query parameters on `GET /tasks`

| Parameter | Example | Meaning |
|---|---|---|
| `done` | `/tasks?done=true` | Only finished (`true`) or open (`false`) tasks |
| `search` | `/tasks?search=milk` | Tasks whose title contains the text (case-insensitive) |
| `limit` | `/tasks?limit=2` | Return at most this many tasks |
| `offset` | `/tasks?limit=2&offset=2` | Skip this many tasks first |

## Example: `curl -i`

```
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy milk"}'

HTTP/1.1 201 Created
date: Sun, 22 Nov 2026 20:18:42 GMT
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

On Windows PowerShell, use `curl.exe` instead of `curl`.

## Full CRUD cycle in Swagger UI

Open http://localhost:8000/docs, click an endpoint, then **Try it out** and **Execute**. Below, a task is marked done with `PUT /tasks/4` and the server answers `200` with the updated task.

![Swagger UI Try it out](docs/swagger-try-it-out.png)

## Design decisions

- **400 instead of 422.** FastAPI rejects bad input with `422` and a long `detail` list by default. The assignment asks for `400` with a short JSON message, so a custom exception handler translates validation errors (missing fields, wrong types, invalid JSON) into `{ "error": "..." }` with status `400`. The OpenAPI docs are adjusted so Swagger UI shows `400`, not a `422` that never happens.
- **Whitespace titles are rejected.** `"   "` counts as empty, so it returns `400`.
- **`done` must be a real boolean.** `"done": "yes"` returns `400` instead of being silently converted.
- **IDs are never reused.** A counter hands out IDs, so deleting task 4 and creating a new one gives id 5, not 4 again. A client holding an old id can never accidentally get a different task.
- **`PUT` needs at least one field.** `{}` returns `400` because an update that changes nothing is almost always a client mistake.

## The mortality experiment

I created two tasks (5 tasks in total), restarted the server, and called `GET /tasks` again: only the 3 example tasks came back and the new ones were gone. The tasks lived in a Python list in the server's memory, so when the process stopped, the list was wiped and rebuilt from the seed data on startup. Keeping data across restarts needs a database, which is next week's topic.

## Why real APIs don't return "everything"

`GET /tasks` without `limit` returns the whole list, which is fine for a handful of tasks. A real table can hold millions of rows: returning all of them at once would be slow, use a lot of memory on the server and the client, and send data the user will never look at. Pagination (`limit` and `offset`) lets the client ask for one page at a time.

## Project structure

```
task-api/
├── main.py            # the whole API
├── requirements.txt   # fastapi, uvicorn
├── docs/              # Swagger screenshots used in this README
└── README.md
```
