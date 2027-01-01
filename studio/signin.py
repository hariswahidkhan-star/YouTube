"""Sign-in for the connector: Claude asks, the owner types the panel password, Claude gets a token."""
import hashlib
import hmac
import secrets
import time
from urllib.parse import urlparse

from mcp.server.auth.provider import AccessToken, AuthorizationCode, AuthorizeError, RefreshToken, RegistrationError, construct_redirect_uri
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

HOUR, SCOPE = 3600, "studio"
ALLOWED = ("claude.ai", "claude.com", "localhost", "127.0.0.1")


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


class Password:
    """One password, with a pause after five wrong tries."""

    def __init__(self, value):
        self.value, self.wrong, self.until = value, 0, 0.0

    def check(self, given):
        if time.time() < self.until:
            return False
        if hmac.compare_digest(given.encode(), self.value.encode()):
            self.wrong = 0
            return True
        self.wrong += 1
        if self.wrong % 5 == 0:
            self.until = time.time() + 60
        return False


class SignIn:
    def __init__(self, store, base):
        self.store, self.base, self.waiting, self.codes = store, base, {}, {}

    async def get_client(self, client_id):
        c = self.store.get(f"oauth:client:{client_id}")
        return OAuthClientInformationFull.model_validate(c) if c else None

    async def register_client(self, client):
        for u in client.redirect_uris or []:
            if urlparse(str(u)).hostname not in ALLOWED:
                raise RegistrationError("invalid_redirect_uri", "only Claude can connect to this studio")
        self.store.set(f"oauth:client:{client.client_id}", client.model_dump(mode="json"))

    async def authorize(self, client, params):
        if urlparse(str(params.redirect_uri)).hostname not in ALLOWED:
            raise AuthorizeError("invalid_request", "only Claude can connect to this studio")
        self.waiting = {k: v for k, v in self.waiting.items() if v[2] > time.time()}
        key = secrets.token_urlsafe(32)
        self.waiting[key] = (client.client_id, params, time.time() + 600)
        return f"{self.base}/signin?request={key}"

    def approve(self, key):
        """Called once the password was right. Returns where to send the browser, or None when the request is old."""
        client_id, p, until = self.waiting.pop(key, (None, None, 0))
        if until < time.time():
            return None
        code = secrets.token_urlsafe(32)
        self.codes[code] = AuthorizationCode(
            code=code, scopes=p.scopes or [SCOPE], expires_at=time.time() + 300, client_id=client_id, code_challenge=p.code_challenge,
            redirect_uri=p.redirect_uri, redirect_uri_provided_explicitly=p.redirect_uri_provided_explicitly, resource=p.resource)
        return construct_redirect_uri(str(p.redirect_uri), code=code, state=p.state)

    async def load_authorization_code(self, client, code):
        c = self.codes.get(code)
        return c if c and c.client_id == client.client_id else None

    def _issue(self, client_id, scopes, resource):
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        for kind, t, life in (("access", access, HOUR), ("refresh", refresh, 90 * 24 * HOUR)):
            self.store.set(f"oauth:{kind}:{digest(t)}", {"client_id": client_id, "scopes": scopes, "resource": resource,
                                                         "expires_at": int(time.time()) + life})
        return OAuthToken(access_token=access, refresh_token=refresh, expires_in=HOUR, scope=" ".join(scopes))

    def _load(self, kind, token):
        d = self.store.get(f"oauth:{kind}:{digest(token)}")
        return d if d and d["expires_at"] > time.time() else None

    def _drop(self, token):
        for kind in ("access", "refresh"):
            self.store.run("delete from settings where key=?", f"oauth:{kind}:{digest(token)}")

    async def exchange_authorization_code(self, client, code):
        self.codes.pop(code.code, None)
        return self._issue(client.client_id, code.scopes, code.resource)

    async def load_refresh_token(self, client, token):
        d = self._load("refresh", token)
        return RefreshToken(token=token, **d) if d and d["client_id"] == client.client_id else None

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        self._drop(refresh_token.token)
        return self._issue(client.client_id, scopes or refresh_token.scopes, refresh_token.resource)

    async def load_access_token(self, token):
        d = self._load("access", token)
        return AccessToken(token=token, **d) if d else None

    async def revoke_token(self, token):
        self._drop(token.token)
