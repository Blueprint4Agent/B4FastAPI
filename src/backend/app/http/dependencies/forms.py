from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordRequestForm

PasswordForm = Annotated[OAuth2PasswordRequestForm, Depends()]
