from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy database models.

    Every model inherits from this class so SQLAlchemy
    can register and manage the database tables.
    """

    pass