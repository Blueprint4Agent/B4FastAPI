from app.modules.credential.domain.policy import CredentialPolicy
from app.modules.user.domain.policy import UserPolicy

EMAIL_PATTERN = UserPolicy.EMAIL_PATTERN
normalize_location = UserPolicy.normalize_location
validate_password = CredentialPolicy.validate_password
