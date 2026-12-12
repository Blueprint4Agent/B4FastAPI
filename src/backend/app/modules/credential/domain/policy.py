from ..exceptions import InvalidPassword


class CredentialPolicy:
    @staticmethod
    def validate_password(value: str) -> None:
        if not 8 <= len(value) <= 24:
            raise InvalidPassword("Password must be between 8 and 24 characters.")
        if not any(char.isupper() for char in value):
            raise InvalidPassword("Password must include at least one uppercase letter.")
        if not any(char.isdigit() for char in value):
            raise InvalidPassword("Password must include at least one number.")
        if not any(not char.isalnum() for char in value):
            raise InvalidPassword("Password must include at least one symbol.")
        if any(char.isspace() for char in value):
            raise InvalidPassword("Password cannot contain spaces.")
