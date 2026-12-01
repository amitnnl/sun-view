"""Atomic, row-locked document sequence numbering service."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system import DocumentSequence


class DocumentSequenceService:
    """Generates gap-free sequential document numbers under SELECT ... FOR UPDATE."""

    @staticmethod
    async def next_number(
        db: AsyncSession,
        *,
        property_id: int,
        doc_type: str,
        fiscal_year: str = "GLOBAL",
        default_prefix: str = "DOC-",
        padding: int = 5,
    ) -> str:
        stmt = (
            select(DocumentSequence)
            .where(
                DocumentSequence.property_id == property_id,
                DocumentSequence.doc_type == doc_type,
                DocumentSequence.fiscal_year == fiscal_year,
            )
            .with_for_update()
        )
        seq = (await db.execute(stmt)).scalar_one_or_none()
        if seq is None:
            try:
                async with db.begin_nested():
                    seq = DocumentSequence(
                        property_id=property_id,
                        doc_type=doc_type,
                        fiscal_year=fiscal_year,
                        prefix=default_prefix,
                        next_number=1,
                        padding=padding,
                    )
                    db.add(seq)
                    await db.flush()
            except IntegrityError:
                pass
            seq = (await db.execute(stmt)).scalar_one()

        current = seq.next_number
        seq.next_number = current + 1
        await db.flush()
        return f"{seq.prefix}{str(current).zfill(seq.padding)}"
