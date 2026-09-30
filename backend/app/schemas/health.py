from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Service health status")
    service: str = Field(default="land-record-digitization", description="Service slug")
    version: str = Field(description="Application version")
    environment: str = Field(description="Deployment environment")
