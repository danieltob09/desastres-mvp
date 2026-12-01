from pydantic import BaseModel, Field, SecretStr


class LoginRequest(BaseModel):
    correo: str = Field(
        min_length=3,
        max_length=150
    )
    contrasena: SecretStr = Field(
        min_length=1,
        max_length=256
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthenticatedUser(BaseModel):
    id_usuario: int
    nombres: str
    apellidos: str
    rol: str
