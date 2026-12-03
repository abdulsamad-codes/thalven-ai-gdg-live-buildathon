"""GitLab Handbook Iteration 1 scope, department boundary, and answer evidence tests."""

from __future__ import annotations

from pathlib import Path

from thalven.auth.tokens import Identity
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.embeddings import OfflineHashEmbedder
from thalven.ingestion.handbook import answer_with_citations, select_handbook_files
from thalven.schemas import ChunkRecord, DocumentRecord

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sample_docs" / "handbook-source"


def test_default_handbook_selection_is_stratified_and_includes_pdf() -> None:
    selected = select_handbook_files(SOURCE, limit=50)
    markdown_counts = {name: sum(item.department == name and item.path.suffix == ".md" for item in selected)
                       for name in ("Engineering", "Finance", "Legal", "People", "Security")}
    assert markdown_counts == {name: 50 for name in markdown_counts}
    assert any(item.department == "Legal" and item.path.suffix == ".pdf" for item in selected)
    assert all(item.source_url.startswith("https://handbook.gitlab.com/") for item in selected)


def test_full_selection_includes_entire_handbook_markdown_corpus() -> None:
    selected = select_handbook_files(SOURCE, full=True)
    expected_markdown = sum(1 for path in (SOURCE / "content/handbook").rglob("*.md") if path.is_file())
    assert sum(item.path.suffix.lower() == ".md" for item in selected) == expected_markdown
    assert any(item.department == "Unclassified" for item in selected)


def test_sqlite_candidate_filter_excludes_finance_and_legal_before_ranking(tmp_path: Path) -> None:
    repository = SQLiteRepository(f"sqlite:///{tmp_path / 'department.db'}")
    try:
        for department, secret in (("Engineering", "engineering build pipeline"),
                                   ("Finance", "finance payroll ledger"),
                                   ("Legal", "legal contract clause")):
            document_id = f"doc-{department.lower()}"
            metadata = {"source_path": f"content/handbook/{department.lower()}/page.md",
                        "source_url": f"https://handbook.gitlab.com/content/handbook/{department.lower()}/page/",
                        "department": department}
            document = DocumentRecord(
                id=document_id, tenant_id="gitlab-handbook", title=f"{department} page",
                source_type="gitlab_handbook", department=department, classification="internal",
                allowed_roles=["employee", "admin"], content_hash=f"hash-{department}", metadata=metadata,
                created_by="test",
            )
            chunk = ChunkRecord(
                id=f"{document_id}:0", document_id=document_id, tenant_id="gitlab-handbook",
                department=department, chunk_index=0, section_heading=f"{department} operations",
                content=secret, classification="internal", allowed_roles=["employee", "admin"],
                embedding=OfflineHashEmbedder().embed([secret])[0], metadata=metadata,
            )
            repository.insert_document(document, [chunk])

        engineering = Identity("gitlab-handbook", "eng-user", "employee", "session", "Engineering")
        candidates = repository.authorized_candidate_chunks(engineering)
        assert candidates
        assert {chunk["department"] for chunk in candidates} == {"Engineering"}
        assert not any("payroll" in chunk["content"] or "contract" in chunk["content"] for chunk in candidates)

        response = answer_with_citations("How does the engineering build pipeline work?", candidates)
        assert response["citations"] == [{
            "source_url": "https://handbook.gitlab.com/content/handbook/engineering/page/",
            "source_path": "content/handbook/engineering/page.md", "department": "Engineering",
            "heading": "Engineering operations", "page": 1, "chunk_id": "doc-engineering:0",
        }]
        assert "engineering build pipeline" in response["answer"]
    finally:
        repository.close()


def test_unsupported_handbook_query_abstains() -> None:
    response = answer_with_citations("What is the launch date for the Mars colony?", [{
        "id": "c1", "content": "The engineering handbook describes merge request review practices.",
        "department": "Engineering", "metadata": {"source_path": "engineering/review.md"},
    }])
    assert response["citations"] == []
    assert "don't have enough information" in response["answer"]


def test_postgres_rls_has_forced_department_policy_and_transaction_local_claim() -> None:
    migration = (ROOT / "migrations" / "001_init.sql").read_text(encoding="utf-8")
    session = (ROOT / "src" / "thalven" / "db" / "session.py").read_text(encoding="utf-8")
    for table in ("documents", "document_chunks"):
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in migration
        assert f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY" in migration
    assert "department = current_setting('app.current_department', true)" in migration
    assert "SET LOCAL app.current_department" in session
