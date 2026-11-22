# Task API

![Python](https://img.shields.io/badge/Python-3.10+-9d4edd?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-e0559b?logo=fastapi&logoColor=white)
![Storage](https://img.shields.io/badge/storage-in--memory-7b2cbf)

A small to-do list API I built with FastAPI. You can create, read, update and delete tasks, and everything lives in a Python list, so it all disappears when the server stops. That part is on purpose. Databases come next week.

This is my W2 assignment for the FlyRank AI Internship (Backend AI Engineering track).

![Swagger UI](docs/swagger-overview.png)

## Running it

You need Python 3.10 or newer.

```bash
git clone https://github.com/ruaa-diab/task-api.git
cd task-api
python -m venv venv
venv\Scripts\activate          # on Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

The last line is the one that starts the server. After that the API is at http://localhost:8000 and the docs are at http://localhost:8000/docs.

## Endpoints

| Method | Path | What it does | Success | Errors |
|---|---|---|---|---|
| GET | `/` | Describes the API | 200 | |
| GET | `/health` | Says the server is alive | 200 | |
| GET | `/tasks` | Lists tasks | 200 | 400 |
| GET | `/tasks/{id}` | Gets one task | 200 | 404 |
| POST | `/tasks` | Creates a task | 201 | 400 |
| PUT | `/tasks/{id}` | Changes the title, done, or both | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Deletes a task | 204 | 404 |
| GET | `/stats` | Counts total, done and open tasks | 200 | |
| POST | `/reset` | Puts the 3 example tasks back | 200 | |

A task is just `{ "id": 1, "title": "Buy milk", "done": false }`. Errors always come back as JSON with one field, like `{ "error": "Task 99 not found" }`.

`GET /tasks` also takes a few optional query parameters. `?done=true` shows only finished tasks, `?search=milk` matches part of the title (case doesn't matter), and `?limit=2&offset=2` gives you the second page of two.

## What a request looks like

```
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy milk"}'

HTTP/1.1 201 Created
date: Sun, 22 Nov 2026 20:18:42 GMT
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

If you're on Windows PowerShell, type `curl.exe`, because plain `curl` there is a different command.

Here's the same kind of thing from Swagger UI. I marked task 4 as done with "Try it out" and got a 200 back with the updated task:

![Try it out in Swagger UI](docs/swagger-try-it-out.png)

## Choices I made

FastAPI rejects bad input with a 422 and a long list of details by default. The assignment wanted a 400 with a short message, so I added an exception handler that turns those errors into `{ "error": "..." }` with status 400. I also removed the 422 from the generated docs, since the API never actually sends it.

A title made of only spaces counts as empty and gets a 400. Same for `"done": "yes"`: it has to be a real `true` or `false`, otherwise it's rejected instead of being quietly converted.

IDs never get reused. If you delete task 4 and create a new one, it gets 5. That way someone holding an old ID can't end up looking at a different task by accident.

A `PUT` with an empty body (`{}`) returns 400. An update that changes nothing is almost always a mistake on the client side.

I also gave the Swagger page a pink and purple theme (`swagger_theme.css`), because the default one is a bit boring.

## What happens when you restart

I added two tasks, so there were 5, then restarted the server and asked for the list again. Only the original 3 came back. The tasks were sitting in a Python list in memory, and when the process stopped that list went with it. On startup the code rebuilds it from the 3 example tasks, and nothing I added survives.

## Why `limit` and `offset` exist

With 5 tasks, returning everything is fine. With a few million rows it would take ages to send, and most of it would never get looked at. Pagination lets the client ask for one page at a time.

## Files

```
task-api/
├── main.py              the whole API
├── swagger_theme.css    pink/purple styling for /docs
├── requirements.txt     fastapi and uvicorn
├── docs/                screenshots used here
└── README.md
```
