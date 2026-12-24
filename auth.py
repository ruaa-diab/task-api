"""Everything that touches Supabase Auth lives here."""
import logging
import os

import httpx

# Empty when they aren't set, so the task endpoints still work without Supabase
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

log = logging.getLogger("uvicorn.error")


def check_connection():
    """Runs once at startup, so a wrong URL or key shows up straight away."""
    try:
        httpx.get(
            f"{SUPABASE_URL}/auth/v1/health", headers={"apikey": SUPABASE_KEY}, timeout=5
        ).raise_for_status()
        log.info("Server running and connected to Supabase")
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        log.warning("Can't reach Supabase, so /auth and /protected won't work: %s", exc)
