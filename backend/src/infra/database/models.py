import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    INDEXED = "indexed"
    FAILED = "failed"


class DocumentStage(StrEnum):
    EXTRACTED = "extracted"
    CHUNKED = "chunked"
    INDEXED = "indexed"


class Base(DeclarativeBase):
    pass


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    uploaded_by: Mapped[str | None] = mapped_column(String(255))
    total_files: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    documents: Mapped[list["Document"]] = relationship(back_populates="upload")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    upload_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("uploads.id"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    blob_path: Mapped[str] = mapped_column(String(1024))

    status: Mapped[str] = mapped_column(String(16), default=DocumentStatus.QUEUED, index=True)
    stage: Mapped[str | None] = mapped_column(String(16))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)

    page_count: Mapped[int | None] = mapped_column(Integer)
    pdf_author: Mapped[str | None] = mapped_column(String(512))
    pdf_creator: Mapped[str | None] = mapped_column(String(512))
    pdf_created_at: Mapped[str | None] = mapped_column(String(64))
    pdf_modified_at: Mapped[str | None] = mapped_column(String(64))

    chunk_count: Mapped[int | None] = mapped_column(Integer)
    embedding_model: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    upload: Mapped[Upload] = relationship(back_populates="documents")


SALES_SCHEMA = "vendas"


class Sale(Base):
    __tablename__ = "vendas"
    __table_args__ = (
        UniqueConstraint("source_file", "sale_id", name="uq_vendas_source_file_sale_id"),
        {"schema": SALES_SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    # sale_id vem do CSV e repete entre arquivos; a unicidade é (source_file, sale_id).
    source_file: Mapped[str] = mapped_column(String(255))
    sale_id: Mapped[int] = mapped_column(Integer)
    product_name: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    quantity: Mapped[int] = mapped_column(Integer)
    sale_date: Mapped[date] = mapped_column(Date)
    manufacturer: Mapped[str] = mapped_column(Text)
    branch_code: Mapped[int] = mapped_column(Integer)
    vendor_code: Mapped[int] = mapped_column(Integer)
    payment_form: Mapped[int] = mapped_column(Integer)
