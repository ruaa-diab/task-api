"""Everything that touches Supabase Auth lives here."""
import logging
import os
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthError, AuthRetryableError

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


class AuthFailure(Exception):
    """main.py turns this into a JSON error with the given status."""

    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


def supabase_auth():
    # A new client for each request. The SDK's client remembers whoever logged in
    # last, so sharing one between users would mix up their sessions.
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise AuthFailure(503, "Supabase isn't set up, check SUPABASE_URL and SUPABASE_KEY")
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(SUPABASE_URL, SUPABASE_KEY, options).auth


def call_supabase(function, *args):
    """Run one SDK call. Problems on Supabase's side become a 503 or 429 here, and
    what's left (an AuthError) means Supabase said no to this user."""
    try:
        return function(*args)
    except (AuthRetryableError, httpx.HTTPError) as exc:
        raise AuthFailure(503, "Can't reach Supabase, try again in a moment") from exc
    except AuthError as exc:
        status = getattr(exc, "status", None) or 0
        if status == 429:
            raise AuthFailure(429, "Too many attempts, try again later") from exc
        if status >= 500:
            raise AuthFailure(503, "Supabase had a problem, try again in a moment") from exc
        raise


# ---------- Models ----------

class Credentials(BaseModel):
    email: str = Field(min_length=1, examples=["test@example.com"])
    password: str = Field(min_length=1, examples=["password123"])


class User(BaseModel):
    id: str
    email: str = Field(examples=["test@example.com"])
    created_at: str = Field(examples=["2026-12-25T00:30:00+00:00"])


class Tokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(examples=[3600], description="Seconds until the access token expires")


def to_user(user):
    return User(id=user.id, email=user.email, created_at=user.created_at.isoformat())


class AuthErrorMessage(BaseModel):
    error: str


def errors(**examples):
    """The error answers shown in /docs, like errors(e401="Access token required")."""
    return {int(code[1:]): {"model": AuthErrorMessage, "description": text,
                            "content": {"application/json": {"example": {"error": text}}}}
            for code, text in examples.items()}


# ---------- Endpoints ----------

router = APIRouter()


@router.post("/auth/signup", status_code=201, response_model=User, tags=["auth"],
             summary="Create an account",
             responses=errors(e400="Password should be at least 6 characters.", e409="User already registered"))
def signup(body: Credentials):
    try:
        result = call_supabase(supabase_auth().sign_up, body.model_dump())
    except AuthError as exc:  # weak password, not a real email, already registered
        status = 409 if exc.code in ("user_already_exists", "email_exists") else 400
        raise AuthFailure(status, exc.message) from exc
    return to_user(result.user)


@router.post("/auth/login", response_model=Tokens, tags=["auth"],
             summary="Log in and get an access token",
             responses=errors(e400="Invalid password: Field required", e401="Invalid login credentials"))
def login(body: Credentials):
    try:
        result = call_supabase(supabase_auth().sign_in_with_password, body.model_dump())
    except AuthError as exc:
        if exc.code == "email_not_confirmed":
            raise AuthFailure(401, "Confirm your email first, then log in") from exc
        raise AuthFailure(401, "Invalid login credentials") from exc
    session = result.session
    return Tokens(access_token=session.access_token, refresh_token=session.refresh_token,
                  expires_in=session.expires_in)


@router.get("/public/info", tags=["public"], summary="Anyone can read this")
def public_info():
    return {"message": "Welcome stranger! This info is public."}


# ---------- The guard ----------

@dataclass
class Session:
    user: User
    token: str


# Reads "Authorization: Bearer <token>" and adds the Authorize button to /docs.
# auto_error=False gives us None for a missing or badly written header, so we can
# answer with our own message.
bearer = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login")


def require_login(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """Runs before every protected route. The route only starts if this returns."""
    if credentials is None:
        raise AuthFailure(401, "Access token required")
    token = credentials.credentials
    try:
        result = call_supabase(supabase_auth().get_user, token)
    except AuthError as exc:  # expired, changed, logged out, or never a token at all
        raise AuthFailure(401, "Invalid or expired token") from exc
    return Session(user=to_user(result.user), token=token)


# Write "session: LoggedIn" in a route's arguments to protect it
LoggedIn = Annotated[Session, Depends(require_login)]


@router.get("/protected/profile", response_model=User, tags=["protected"],
            summary="Your account details", responses=errors(e401="Access token required"))
def profile(session: LoggedIn):
    return session.user


@router.get("/protected/dashboard", tags=["protected"], summary="A second protected page",
            responses=errors(e401="Access token required"))
def dashboard(session: LoggedIn):
    return {"message": f"Welcome back, {session.user.email}"}


@router.post("/auth/logout", status_code=204, tags=["auth"], summary="Log out",
             responses=errors(e401="Access token required"))
def logout(session: LoggedIn):
    try:
        # "local" ends this session only. The SDK's default logs you out everywhere.
        call_supabase(supabase_auth().admin.sign_out, session.token, "local")
    except AuthError as exc:  # the session ended between the guard and here
        raise AuthFailure(401, "Invalid or expired token") from exc
    return Response(status_code=204)
