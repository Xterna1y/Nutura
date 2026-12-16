"""Every error leaves the API in the one envelope from handover section 5.3."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


class FieldError(BaseModel):
    field: str
    code: str


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: list[FieldError] = []


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: list[FieldError] | None = None):
        super().__init__(message)
        self.status = status
        self.body = ErrorBody(code=code, message=message, fields=fields or [])


def not_found(what: str) -> AppError:
    return AppError(404, "NOT_FOUND", f"{what} not found")


def _json(status: int, body: ErrorBody) -> JSONResponse:
    return JSONResponse(ErrorEnvelope(error=body).model_dump(), status_code=status)


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return _json(exc.status, exc.body)

    @app.exception_handler(RequestValidationError)
    async def validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            FieldError(field=".".join(str(p) for p in e["loc"][1:]), code=str(e["type"]).upper())
            for e in exc.errors()
        ]
        return _json(422, ErrorBody(code="VALIDATION_FAILED", message="Check the request", fields=fields))

    @app.exception_handler(HTTPException)
    async def http(_: Request, exc: HTTPException) -> JSONResponse:
        return _json(exc.status_code, ErrorBody(code=f"HTTP_{exc.status_code}", message=str(exc.detail)))
