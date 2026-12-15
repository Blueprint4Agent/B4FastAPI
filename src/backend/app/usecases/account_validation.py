from app.modules.credential.domain.policy import CredentialPolicy
from app.modules.user.domain.policy import UserPolicy

EMAIL_PATTERN = UserPolicy.EMAIL_PATTERN
validate_password = CredentialPolicy.validate_password
