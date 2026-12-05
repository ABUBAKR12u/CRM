from fastapi import APIRouter, HTTPException, status
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy import or_, select

from app.database.Base import MyDb
from app.model.audit_logs import AuditAction
from app.model.documents import DocCategory, Document
from app.model.memberships import Membership, Role
from app.scheme.documents import DocumentAdd, DocumentResponse
from app.utils.audit import log_audit
from app.utils.permissions import team_ids
from app.utils.security import CurrentMember

router = APIRouter(tags=["Documents"], prefix="/documents")


def visible_documents(member: Membership):
    query = select(Document).where(Document.organization_id == member.organization_id)
    if member.role is Role.admin:
        return query
    conditions = [Document.shared.is_(True), Document.owner_id == member.user_id]
    if member.role is Role.manager:
        conditions.append(Document.owner_id.in_(team_ids(member)))
    return query.where(or_(*conditions))


def document_response(member: Membership, document: Document) -> dict:
    data = {field: getattr(document, field) for field in DocumentResponse.model_fields if field != "can_delete"}
    data["can_delete"] = member.role is Role.admin or document.owner_id == member.user_id
    return data


async def check_document(db, member: Membership, document_id: int) -> Document:
    document = await db.scalar(visible_documents(member).where(Document.id == document_id))
    if not document:
        raise HTTPException(404, "notFound")
    return document


@router.get("/", response_model=Page[DocumentResponse])
async def list_documents(db: MyDb, current_member: CurrentMember, category: DocCategory | None = None):
    query = visible_documents(current_member)
    if category is not None:
        query = query.where(Document.category == category)
    return await apaginate(
        db,
        query.order_by(Document.updated_at.desc(), Document.id.desc()),
        transformer=lambda documents: [document_response(current_member, document) for document in documents],
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: int, db: MyDb, current_member: CurrentMember):
    return document_response(current_member, await check_document(db, current_member, document_id))


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def add_document(document: DocumentAdd, db: MyDb, current_member: CurrentMember):
    obj = Document(
        **document.model_dump(), organization_id=current_member.organization_id, owner_id=current_member.user_id
    )
    db.add(obj)
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.doc_create, obj.title)
    await db.commit()
    await db.refresh(obj, ["owner"])
    return document_response(current_member, obj)


@router.delete("/{document_id}")
async def delete_document(document_id: int, db: MyDb, current_member: CurrentMember):
    obj = await check_document(db, current_member, document_id)
    if not document_response(current_member, obj)["can_delete"]:
        raise HTTPException(403, "forbidden")
    log_audit(db, current_member.organization_id, current_member.user, AuditAction.doc_delete, obj.title)
    await db.delete(obj)
    await db.commit()
    return {"msg": "Document deleted successfully"}
