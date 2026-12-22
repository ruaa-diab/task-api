# Task API

![Python](https://img.shields.io/badge/Python-3.10+-9d4edd?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-e0559b?logo=fastapi&logoColor=white)
![Storage](https://img.shields.io/badge/storage-SQLite-7b2cbf)

A small to-do list API I built with FastAPI. You can create, read, update and delete tasks, and they're saved in a SQLite database, so they're still there after the server restarts.

I built it for the FlyRank AI Internship (Backend AI Engineering track). In week 2 the tasks lived in a Python list. In week 3 (BE-02) I swapped the list for SQLite and kept the API the same.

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

The last line is the one that starts the server. The first time it runs, it creates `tasks.db` with 3 example tasks in it. There's nothing else to install or set up, because SQLite comes with Python.

After that the API is at http://localhost:8000 and the docs are at http://localhost:8000/docs.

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

`GET /tasks` also takes a few optional query parameters. `?done=true` shows only finished tasks, `?search=milk` matches part of the title (case doesn't matter), and `?limit=2&offset=2` gives you the second page of two. `?sort=title` orders them alphabetically.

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

## The database

I went with SQLite because it's a single file with no server to install, so anyone who clones this can run it straight away. For a small API on one machine that's plenty. If several servers had to share the same data, I'd move to PostgreSQL.

The file is `tasks.db`, in the project folder next to `main.py`. It's in `.gitignore`, so it isn't in this repo. Your copy gets made on the first run. To start over, stop the server and delete the file.

This is the table in DB Browser for SQLite, after adding three tasks through the API:

![The tasks table in DB Browser](docs/db-browser-table.png)

And here's a query that shows only the finished ones:

```sql
SELECT * FROM tasks WHERE done = 1;
```

![Running the query in DB Browser](docs/db-browser-query.png)

The other queries are in [`queries.sql`](queries.sql). Changes made in DB Browser show up in the API right away, but only after you press Write Changes. Until then DB Browser keeps the file locked, and a `POST`, `PUT` or `DELETE` waits 5 seconds and then gets a 503 saying the database is busy.

A few details:

- All the SQL is in `database.py`. `main.py` only deals with HTTP, so changing databases later means changing one file.
- Values from the client always go in through `?` placeholders. A task called `'; DROP TABLE tasks;--` is just a task with a strange title.
- SQLite stores `done` as 0 or 1. The code turns it back into `true` or `false`, so the JSON didn't change.
- Every task also has `created_at` and `updated_at` (in UTC). They're only in the database, because adding them to the responses would change the API.
- The example tasks are added whenever the server starts with an empty table. If you delete every task and restart, they come back with new ids.

## What happens when you restart

In week 2, anything you added was gone after a restart and only the 3 examples came back. Now there's a file on disk. Add two tasks, restart, and `GET /tasks` still returns all 5.

## Why `limit` and `offset` exist

With 5 tasks, returning everything is fine. With a few million rows it would take ages to send, and most of it would never get looked at. Pagination lets the client ask for one page at a time.

## Files

```
task-api/
├── main.py              the endpoints
├── database.py          all the SQL
├── queries.sql          queries to try in DB Browser
├── swagger_theme.css    pink/purple styling for /docs
├── requirements.txt     fastapi and uvicorn
├── docs/                screenshots used here
└── README.md
```
