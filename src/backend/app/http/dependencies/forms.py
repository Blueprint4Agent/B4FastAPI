from typing import Annotated, TypeVar

from fastapi import Depends
from fastapi.exceptions import RequestValidationError
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ValidationError

PasswordForm = Annotated[OAuth2PasswordRequestForm, Depends()]

FormModel = TypeVar("FormModel", bound=BaseModel)


def validate_password_form(model: type[FormModel], form: OAuth2PasswordRequestForm) -> FormModel:
    """Run the same input model for OAuth form and JSON sign-in."""
    try:
        return model.model_validate({"email": form.username, "password": form.password})
    except ValidationError as exc:
        errors = exc.errors(include_input=False, include_url=False)
        for error in errors:
            location = error["loc"]
            if location[:1] == ("email",):
                location = ("username", *location[1:])
            error["loc"] = ("body", *location)
        raise RequestValidationError(errors) from exc
