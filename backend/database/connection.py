"""Settings and database connection. Private values are read from backend/.env."""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    # hide_input_in_errors keeps passwords out of error messages.
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8-sig",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: str
    jwt_secret: str = Field(min_length=32)
    storage_dir: Path = BACKEND_DIR / "storage"
    covers_single_use: bool = False  # True: never use the same photo twice
    # Folder with the 10 normal photos that SHAP compares with. A relative
    # path starts at the project folder.
    shap_reference_dir: Path = Path("assets/covers")

    @field_validator("jwt_secret")
    @classmethod
    def reject_placeholder(cls, value: str) -> str:
        if value.startswith("REPLACE_"):
            raise ValueError("Set a real JWT_SECRET in backend/.env")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


class Base(DeclarativeBase):
    # Fixed constraint names make later migrations predictable.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


@lru_cache
def get_engine() -> Engine:
    # hide_parameters keeps user data out of database error messages.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )


def get_db() -> Iterator[Session]:
    """Give one database session to a request, then close it."""
    with Session(get_engine()) as session:
        yield session
