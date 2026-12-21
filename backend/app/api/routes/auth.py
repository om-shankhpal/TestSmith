
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.security.auth import (
    authenticate_password,
    get_cookie_settings,
    require_authenticated_user,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
):
    token = authenticate_password(
        request,
        payload.password,
    )

    response.set_cookie(
        value=token,
        **get_cookie_settings(),
    )

    response.headers["Cache-Control"] = "no-store"

    return {
        "authenticated": True,
        "message": "Login successful.",
    }


@router.post("/logout")
def logout(response: Response):
    cookie_settings = get_cookie_settings()

    response.delete_cookie(
        key=cookie_settings["key"],
        path=cookie_settings["path"],
        secure=cookie_settings["secure"],
        httponly=True,
        samesite=cookie_settings["samesite"],
    )

    response.headers["Cache-Control"] = "no-store"

    return {
        "authenticated": False,
        "message": "Logged out successfully.",
    }


@router.get(
    "/me",
    dependencies=[Depends(require_authenticated_user)],
)
def current_user(response: Response):
    response.headers["Cache-Control"] = "no-store"

    return {
        "authenticated": True,
    }
