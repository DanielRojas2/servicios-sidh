"""Modelos SQLAlchemy de tablas catálogo según el diccionario de datos."""

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    categoria: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)


class Nacionalidad(Base):
    __tablename__ = "nacionalidades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nacionalidad: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    codificacion: Mapped[str] = mapped_column(String(4), unique=True, nullable=False)


class TipoEstablecimiento(Base):
    __tablename__ = "tipos_establecimiento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipo_establecimiento: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)


class TipoHabitacion(Base):
    __tablename__ = "tipos_habitaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipo_habitacion: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)


class Profesion(Base):
    __tablename__ = "profesiones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profesion: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
