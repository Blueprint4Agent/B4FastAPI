from enum import StrEnum

from pydantic import BaseModel, Field


class OAuthProvider(StrEnum):
    GOOGLE = "google"
    GITHUB = "github"


class OAuthProviderPublicConfig(BaseModel):
    provider: OAuthProvider
    start_path: str = Field(description="Backend endpoint path to start OAuth login.")


class OAuthProvidersResponse(BaseModel):
    providers: list[OAuthProviderPublicConfig]
