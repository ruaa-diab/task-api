-- The app runs this every time it starts. IF NOT EXISTS makes that safe.
CREATE TABLE IF NOT EXISTS tasks (
    id         BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title      TEXT        NOT NULL,
    done       BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Lets GET /tasks?search=... find matches without reading every row.
-- A normal index can't do that when the text may be anywhere in the title.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS tasks_title_search ON tasks USING gin (title gin_trgm_ops);
