from fastapi import APIRouter, HTTPException, Depends, Response

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from pydantic import BaseModel, EmailStr, Field, SecretStr

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from jwt.exceptions import InvalidTokenError

from database import engine
from security import hash_password, verify_password
from tokens import create_access_token, decode_access_token


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


bearer_scheme = HTTPBearer(auto_error=False)

DUMMY_HASH = hash_password("NotARealUserPassword123!")


# Registration request model

class RegisterUser(BaseModel):

    name: str = Field(
        min_length=1,
        max_length=100
    )

    email: EmailStr

    password: SecretStr


# Login request model

class LoginUser(BaseModel):

    email: EmailStr

    password: SecretStr


# Registration endpoint

@router.post("/register", status_code=201)
def register(user: RegisterUser):

    name = user.name.strip()

    email = str(user.email).lower()

    password = user.password.get_secret_value()


    if not name:

        raise HTTPException(
            status_code=400,
            detail="Name cannot be empty"
        )


    if not 15 <= len(password) <= 128:

        raise HTTPException(
            status_code=400,
            detail="Password must contain 15 to 128 characters"
        )


    hashed_password = hash_password(password)


    try:

        with engine.begin() as connection:

            result = connection.execute(

                text("""
                    INSERT INTO users (
                        name,
                        email,
                        password_hash
                    )

                    VALUES (
                        :name,
                        :email,
                        :password_hash
                    )

                    ON CONFLICT (email) DO NOTHING

                    RETURNING id, name, email
                """),

                {
                    "name": name,
                    "email": email,
                    "password_hash": hashed_password
                }

            ).mappings().first()


            if result is None:

                raise HTTPException(
                    status_code=409,
                    detail="Account already exists"
                )


            registered_user = dict(result)


        return {

            "message": "Registration successful",

            "user": registered_user

        }


    except SQLAlchemyError:

        raise HTTPException(
            status_code=500,
            detail="Unable to register user"
        )


# Login endpoint

@router.post("/login")
def login(user: LoginUser, response: Response):

    email = str(user.email).lower()

    password = user.password.get_secret_value()


    invalid_credentials = HTTPException(
        status_code=401,
        detail="Invalid email or password",
        headers={"WWW-Authenticate": "Bearer"}
    )


    if not 15 <= len(password) <= 128:
        raise invalid_credentials


    try:

        with engine.connect() as connection:

            result = connection.execute(

                text("""
                    SELECT id, name, email, password_hash
                    FROM users
                    WHERE email = :email
                """),

                {"email": email}

            ).mappings().first()


    except SQLAlchemyError:

        raise HTTPException(
            status_code=500,
            detail="Unable to log in"
        )


    # Verify password

    stored_hash = (
        result["password_hash"]
        if result is not None
        else DUMMY_HASH
    )

    password_valid = verify_password(
        password,
        stored_hash
    )

    if result is None or not password_valid:
        raise invalid_credentials


    # Generate JWT token

    access_token = create_access_token(result["id"])


    response.headers["Cache-Control"] = "no-store"

    return {

        "message": "Login successful",

        "access_token": access_token,

        "token_type": "bearer",

        "user": {
            "id": result["id"],
            "name": result["name"],
            "email": result["email"]
        }

    }


# Get authenticated user

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
):

    credentials_error = HTTPException(
        status_code=401,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"}
    )


    if credentials is None:
        raise credentials_error


    try:

        payload = decode_access_token(
            credentials.credentials
        )

        user_id = int(payload["sub"])

        if not 1 <= user_id <= 2147483647:
            raise credentials_error


    except (InvalidTokenError, ValueError, TypeError, KeyError):

        raise credentials_error


    try:

        with engine.connect() as connection:

            result = connection.execute(

                text("""
                    SELECT id, name, email
                    FROM users
                    WHERE id = :user_id
                """),

                {"user_id": user_id}

            ).mappings().first()


    except SQLAlchemyError:

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve user"
        )


    if result is None:
        raise credentials_error


    from database import LOCAL
    profile = dict(result)
    profile["role"] = "student"
    if LOCAL:
        with engine.connect() as db:
            if db.scalar(text("SELECT 1 FROM admins WHERE user_id=:id"), {"id": user_id}):
                profile["role"] = "admin"
    return profile


# Protected profile endpoint

@router.get("/me")
def read_profile(
    current_user: dict = Depends(get_current_user)
):

    return current_user