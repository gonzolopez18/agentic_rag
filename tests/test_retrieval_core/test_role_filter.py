from __future__ import annotations

from langchain_core.documents import Document

from common.schemas import Role
from retrieval_core.role_filter import filter_by_role

_DOCS = [
    Document(page_content="doc público", metadata={"visibility": "public"}),
    Document(page_content="doc interno", metadata={"visibility": "internal"}),
    Document(page_content="sin metadata"),
]


def test_public_only_sees_public_docs():
    result = filter_by_role(_DOCS, Role.PUBLIC)
    assert [d.page_content for d in result] == ["doc público"]


def test_crew_sees_public_and_internal():
    result = filter_by_role(_DOCS, Role.CREW)
    assert {d.page_content for d in result} == {"doc público", "doc interno"}


def test_admin_sees_public_and_internal():
    result = filter_by_role(_DOCS, Role.ADMIN)
    assert {d.page_content for d in result} == {"doc público", "doc interno"}


def test_empty_input():
    assert filter_by_role([], Role.ADMIN) == []
