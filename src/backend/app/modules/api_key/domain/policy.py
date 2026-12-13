from ..exceptions import InvalidAPIKey


class APIKeyPolicy:
    PREFIX = "sk_live_"
    SECRET_BYTES = 32
    VISIBLE_LENGTH = 12

    @staticmethod
    def normalize(raw: str) -> str:
        value = raw.strip()
        if not value:
            raise InvalidAPIKey()
        return value
