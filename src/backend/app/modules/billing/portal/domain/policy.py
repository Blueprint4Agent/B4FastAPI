from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class PortalPolicy:
    @staticmethod
    def portal_return_url(cancel_url: str) -> str:
        parts = urlsplit(cancel_url)
        query = [
            (k, v)
            for k, v in parse_qsl(parts.query)
            if k not in ("billing_setup", "billing_checkout", "section")
        ]
        query.append(("section", "billing"))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
