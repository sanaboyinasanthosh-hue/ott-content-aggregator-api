from pydantic import BaseModel


class RootResponse(BaseModel):
    message: str
    version: str
    docs_url: str = "/docs"


class HealthResponse(BaseModel):
    status: str
    message: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str


class MessageResponse(BaseModel):
    message: str
