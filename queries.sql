-- The queries from Stage 4, run in DB Browser for SQLite against tasks.db.
-- The table had 6 tasks at the start, 2 of them done.

-- Every task (6 rows)
SELECT * FROM tasks;

-- Only finished tasks (2 rows)
SELECT * FROM tasks WHERE done = 1;

-- How many tasks there are (6)
SELECT COUNT(*) FROM tasks;

-- Mark everything as done (6 rows changed, GET /stats then says "done": 6)
UPDATE tasks SET done = 1;

-- Delete everything that's done (6 rows deleted, GET /tasks then returns [])
DELETE FROM tasks WHERE done = 1;
