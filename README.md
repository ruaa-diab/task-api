# Task API

![Python](https://img.shields.io/badge/Python-3.13-9d4edd?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-e0559b?logo=fastapi&logoColor=white)
![Storage](https://img.shields.io/badge/storage-PostgreSQL-7b2cbf)
![Docker](https://img.shields.io/badge/runs_with-Docker_Compose-c2185b?logo=docker&logoColor=white)

A small to-do list API I built with FastAPI. You can create, read, update and delete tasks. They're saved in PostgreSQL, and one command starts the API and the database together. It also has accounts and login, through Supabase Auth.

I'm building it for the FlyRank AI Internship (Backend AI Engineering track), one assignment at a time:

- Week 2 (BE-01): tasks in a Python list
- Week 3 (BE-02): tasks in SQLite. That version is on the [`be-02-sqlite`](https://github.com/ruaa-diab/task-api/tree/be-02-sqlite) branch, with its README and database screenshots.
- Week 3 (BE-04): Postgres and Docker Compose
- Week 4 (BE-03): signup, login, logout and protected routes

![Swagger UI](docs/swagger-overview.png)

## Running it

You need [Docker](https://docs.docker.com/get-docker/). Python and Postgres run inside the containers, so you don't have to install them.

```bash
git clone https://github.com/ruaa-diab/task-api.git
cd task-api
cp .env.example .env
docker compose up
```

Change the password in `.env` before the first start. Postgres only reads it when it creates the database.

Everything except the login part works without a Supabase project. To use login too, [set that up](#setting-up-supabase) and start it again.

The API is at http://localhost:8000 and the docs are at http://localhost:8000/docs. The first run creates the table and adds 3 example tasks. `docker compose down` stops everything and keeps your tasks. `docker compose down -v` deletes them too.

## Endpoints

| Method | Path | What it does | Needs a token | Success | Errors |
|---|---|---|---|---|---|
| POST | `/auth/signup` | Creates an account | no | 201 | 400, 409 |
| POST | `/auth/login` | Gives you an access token | no | 200 | 400, 401 |
| POST | `/auth/logout` | Ends this session | **yes** | 204 | 401 |
| GET | `/public/info` | A message for anyone | no | 200 | |
| GET | `/protected/profile` | Your id, email and signup date | **yes** | 200 | 401 |
| GET | `/protected/dashboard` | A second protected page | **yes** | 200 | 401 |
| GET | `/` | Describes the API | no | 200 | |
| GET | `/health` | Says the server is alive | no | 200 | |
| GET | `/ready` | Says if Postgres and Redis answer | no | 200 | 503 |
| GET | `/tasks` | Lists tasks | no | 200 | 400 |
| GET | `/tasks/{id}` | Gets one task | no | 200 | 404 |
| POST | `/tasks` | Creates a task | no | 201 | 400 |
| PUT | `/tasks/{id}` | Changes the title, done, or both | no | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Deletes a task | no | 204 | 404 |
| GET | `/stats` | Counts total, done and open tasks | no | 200 | |
| POST | `/reset` | Puts the 3 example tasks back | no | 200 | |

A task is just `{ "id": 1, "title": "Buy milk", "done": false }`. Errors always come back as JSON with one field, like `{ "error": "Task 99 not found" }`. If Postgres is down, the task endpoints return a 503. If Supabase is down, the login ones do.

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

## Setting up Supabase

1. Make a free project at [supabase.com](https://supabase.com).
2. In the project settings, open the API page. Copy the project URL and the anon (publishable) key into `.env`:

   ```
   SUPABASE_URL=https://your-project.supabase.co
   SUPABASE_KEY=your-anon-key
   ```

3. For local testing, turn off **Confirm email** in the project's email sign-in settings. If you leave it on, a new account can't log in until you click the link in the email.
4. Start it with `docker compose up --build`. The log should say `Server running and connected to Supabase`.

`.env` is gitignored, so the key stays on your machine. Don't use the service_role (secret) key here, because it skips all of Supabase's access rules.

## Trying the login

In http://localhost:8000/docs, sign up, log in, and copy the `access_token`. Click **Authorize**, paste it, and the protected routes will work:

![A protected route in Swagger after authorizing](docs/swagger-auth.png)

Or with curl:

```bash
curl -i -X POST http://localhost:8000/auth/login -H "Content-Type: application/json" -d '{"email":"test@example.com","password":"password123"}'
curl -i http://localhost:8000/protected/profile -H "Authorization: Bearer PASTE_TOKEN_HERE"
```

## How the login works

My API never stores passwords. It passes them to Supabase, which checks them and sends back a token. For a protected route, the client sends that token in the `Authorization` header.

The check is in one function, `require_login` in `auth.py`. It runs before the route does, so a route only starts if the token is good. Protecting a new route takes one argument:

```python
@router.get("/protected/dashboard")
def dashboard(session: LoggedIn):
```

A few choices:

- The API asks Supabase about the token on every request. That's slower than checking the signature myself, but a token stops working as soon as you log out.
- Logging out ends that one session. If you're also logged in on your phone, you stay logged in there.
- A wrong password and an email that doesn't exist get the same answer, so nobody can use the login to find out who has an account. Signup does say when an email is already registered.
- Every request gets its own Supabase client. The SDK's client remembers the last person who logged in, so sharing one could mix up two users.

The task endpoints are still open to everyone. Giving each user their own tasks would be the next step.

## The database

Postgres runs in its own container. Its files are in a Docker volume called `pgdata`, outside the container, so deleting the container doesn't delete the tasks. The connection string comes from `.env`, which is gitignored. The table is created by [`schema.sql`](schema.sql).

To look inside the database (this uses the default user and database name from `.env.example`):

```bash
docker compose exec db psql -U tasks tasks -c "SELECT * FROM tasks;"
```

All the SQL is in `database.py`. Values from the client always go in through `%s` placeholders, so a task called `'; DROP TABLE tasks;--` is just a task with a strange title. Every task also has `created_at` and `updated_at`, which stay in the database because adding them to the responses would change the API.

The example tasks are added whenever the app starts with an empty table. If you delete every task and restart, they come back with new ids.

## Did the routes really stay the same?

Yes for the swap itself, but it needed one fix first.

In the SQLite version, `main.py` imported `sqlite3` so it could catch the "database is locked" error. That meant the routes file knew which database was behind it. I moved that into `database.py` in [its own commit](https://github.com/ruaa-diab/task-api/commit/e384cd03f5fd5bc28090b57891078d49b3844b50). After that, the [commit that swaps SQLite for Postgres](https://github.com/ruaa-diab/task-api/commit/6ef94064818e226d2a82ebd9c78703af28003a48) doesn't touch `main.py` at all. The functions in `database.py` kept their names, arguments and results.

`main.py` did change once more after the swap, but only to add the new `/ready` endpoint.

There's no separate service layer here. The routes call `database.py` directly, and for an app this small I think that's enough.

To check the behaviour, the same 4,002 requests went to the original in-memory version and to this one. One answer was different: a title with a broken character used to crash with a 500, and now it gets a 400. Outside that test there's one more difference. Postgres can't store a zero byte (`\u0000`) in text, so a title containing one also gets a 400.

## Do tasks survive a restart?

Yes. The check goes further than a restart, because it deletes the containers and makes new ones:

1. Start the stack, add three tasks, mark one as done and delete another.
2. Save what `GET /tasks` returns.
3. Run `docker compose down`, which removes the app and database containers, then `docker compose up -d`.
4. Call `GET /tasks` again and compare.

Both times it returned:

```json
[{"id":1,"title":"Read the CRUD assignment","done":true},
 {"id":2,"title":"Build the read endpoints","done":false},
 {"id":3,"title":"Push to GitHub","done":false},
 {"id":4,"title":"Buy milk","done":true},
 {"id":5,"title":"Water the plants","done":false}]
```

GitHub Actions repeats this check on every push, starting from a fresh clone. The steps are in [`stack.yml`](.github/workflows/stack.yml) and the results are in the [Actions tab](https://github.com/ruaa-diab/task-api/actions).

## Making search faster

`?search=milk` can match anywhere in a title, so Postgres had to read every row to answer it. I added a trigram index, which stores every 3-letter piece of each title. [`explain.sql`](explain.sql) runs the same query on 200,000 made-up tasks, first without the index and then with it.

Before:

```
Seq Scan on demo  (actual time=3.557..69.865 rows=20 loops=1)
  Filter: (title ~~* '%milk%'::text)
  Rows Removed by Filter: 199980
Execution Time: 69.898 ms
```

After:

```
Bitmap Index Scan on demo_title_search  (actual time=0.016..0.016 rows=20 loops=1)
  Index Cond: (title ~~* '%milk%'::text)
Execution Time: 0.112 ms
```

I shortened the output here. The search text needs at least 3 letters for the index to help. With only a few tasks in the table, Postgres skips it because reading them all is quicker.

## Using it from an AI app

`mcp_server.py` is an MCP server, so an AI app that supports MCP can read and change my tasks. It has three tools (`list_tasks`, `add_task`, `set_done`), one resource (`tasks://stats`) and one prompt (`plan_my_day`). It calls the API over HTTP, so the API's own checks still apply. There's no delete tool on purpose.

With the API running, try it in the MCP Inspector (this one needs Python and Node on your computer):

```bash
pip install -r requirements-mcp.txt
npx @modelcontextprotocol/inspector python mcp_server.py
```

![Calling list_tasks in the MCP Inspector](docs/mcp-inspector.png)

## Redis

Redis is in the compose file because I'll need it for caching later. For now the app only checks that it answers, at `GET /ready`. If Redis is down, tasks still work.

## Why `limit` and `offset` exist

With 5 tasks, returning everything is fine. With a few million rows it would take ages to send, and most of it would never get looked at. Pagination lets the client ask for one page at a time.

## Files

```
task-api/
├── main.py              the endpoints
├── auth.py              signup, login, logout and the token check
├── database.py          all the SQL
├── cache.py             the Redis check
├── mcp_server.py        lets AI apps use the tasks
├── schema.sql           creates the table and the search index
├── explain.sql          the index before/after test
├── Dockerfile           how the app's image is built
├── docker-compose.yml   app, Postgres and Redis
├── .env.example         copy this to .env
├── .github/workflows/   the check that runs on every push
├── swagger_theme.css    pink/purple styling for /docs
├── requirements.txt     Python packages
└── docs/                screenshots used here
```
