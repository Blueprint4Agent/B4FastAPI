import asyncio
import json
from urllib.error import URLError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

from app.config.runtime import application_config, oauth_config

from ..domain.entity import ProviderIdentity
from ..domain.policy import OAuthPolicy
from ..domain.provider import OAuthProviderClient
from ..exceptions import IncompleteProfile, ProviderRequestFailed, TokenExchangeFailed
from ..interface import OAuthSettings


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


class HttpOAuthProvider(OAuthProviderClient):
    def __init__(self):
        self._configs = oauth_config.get_oauth_provider_configs

    def authorization_url(self, provider: str, redirect_uri: str, state: str) -> str:
        config = self._configs()[provider]
        query = dict(client_id=config["client_id"], redirect_uri=redirect_uri, state=state)
        if provider == "google":
            query.update(
                response_type="code",
                scope="openid email profile",
                access_type="online",
                prompt="select_account",
            )
        else:
            query["scope"] = "read:user user:email"
        return config["authorize_url"] + "?" + urlencode(query)

    async def fetch_identity(self, provider: str, code: str, redirect_uri: str) -> ProviderIdentity:
        config = self._configs()[provider]
        form = dict(
            code=code,
            client_id=config["client_id"],
            client_secret=config["client_secret"],
            redirect_uri=redirect_uri,
        )
        if provider == "google":
            form["grant_type"] = "authorization_code"
        payload = await self._request(config["token_url"], form=form)
        token = _text(payload.get("access_token")) if isinstance(payload, dict) else ""
        if not token:
            raise TokenExchangeFailed()

        url = config["userinfo_url"]
        profile = await self._request(url, token=token)
        if not isinstance(profile, dict):
            raise IncompleteProfile()
        email = _text(profile.get("email")).lower()
        # Preserve control characters for the user domain to reject.
        raw_name = profile.get("name")
        name = raw_name if isinstance(raw_name, str) else ""
        if provider == "google":
            return ProviderIdentity(
                _text(profile.get("sub")),
                email,
                name,
                profile.get("email_verified") is True,
            )

        identifier = profile.get("id")
        if type(identifier) is int:
            identifier = str(identifier)
        addresses = await self._request(url.rstrip("/") + "/emails", token=token)
        verified = OAuthPolicy.github_email(
            [
                (
                    _text(item.get("email")).lower(),
                    item.get("primary") is True,
                    item.get("verified") is True,
                )
                for item in (addresses if isinstance(addresses, list) else [])
                if isinstance(item, dict)
            ]
        )
        email = verified or email
        return ProviderIdentity(
            _text(identifier), email, name or _text(profile.get("login")), bool(verified)
        )

    async def _request(
        self, url: str, *, form: dict[str, str] | None = None, token: str | None = None
    ) -> object:
        def send():
            headers = {"Accept": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            body = urlencode(form).encode() if form else None
            with urlopen(Request(url, data=body, headers=headers), timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))

        try:
            return await asyncio.to_thread(send)
        except (URLError, OSError, ValueError) as error:
            raise ProviderRequestFailed() from error


class ProviderSettings(OAuthSettings):
    def provider_names(self) -> list[str]:
        return list(oauth_config.get_oauth_provider_configs())

    def enabled_providers(self) -> list[str]:
        return OAuthPolicy.available(
            oauth_config.OAUTH_ENABLED,
            self.provider_names(),
            oauth_config.get_oauth_validation_errors(),
        )

    def require_provider(self, provider: str) -> None:
        OAuthPolicy.require_provider(provider, self.enabled_providers())

    def callback_destination(self, *, success: bool) -> str:
        path = (
            oauth_config.OAUTH_FRONTEND_SUCCESS_PATH
            if success
            else oauth_config.OAUTH_FRONTEND_FAILURE_PATH
        )
        return urljoin(application_config.APP_BASE_URL.rstrip("/") + "/", path.lstrip("/"))
