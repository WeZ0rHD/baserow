import logging
from typing import List, Tuple

from django.db import connection, transaction
from django.db.models import Count, QuerySet

from baserow.core.assistant.service import (
    KumaError,
    KumaProviderError,
    KumaService,
)
from baserow.core.exceptions import UserNotInWorkspace
from baserow.core.models import (
    AssistantDocument,
    AssistantDocumentChunk,
    AssistantMemory,
    Workspace,
    WorkspaceUser,
)

logger = logging.getLogger(__name__)


class KumaMemoryError(KumaError):
    """Base error raised by the Kuma workspace memory service."""


class KumaMemoryValidationError(KumaMemoryError):
    """Raised when a memory fact or query is invalid."""


class KumaDocumentValidationError(KumaMemoryError):
    """Raised when an uploaded document is invalid or unsupported."""


class KumaMemoryNotFound(KumaMemoryError):
    """Raised when a memory fact does not exist for the user workspace."""


class KumaDocumentNotFound(KumaMemoryError):
    """Raised when a document does not exist for the user workspace."""


class KumaMemoryService:
    """
    Shared workspace memory facts and uploaded text document knowledge base for
    the Kuma assistant. Documents are chunked and indexed in pgvector with the
    same Ollama embedding pipeline as the workspace row semantic search.
    """

    MAX_MEMORY_CONTENT_CHARS = 2000
    MAX_PROMPT_FACTS = 30
    MAX_PROMPT_CHARS = 4000
    MAX_FACT_CHARS = 500

    MAX_DOCUMENT_NAME_LENGTH = 255
    MAX_DOCUMENT_CONTENT_CHARS = 200_000
    MAX_UPLOAD_BYTES = 300_000
    ALLOWED_DOCUMENT_EXTENSIONS = (
        ".txt",
        ".md",
        ".markdown",
        ".csv",
        ".json",
        ".log",
    )
    CHUNK_SIZE = 1100
    CHUNK_OVERLAP = 150
    EMBED_BATCH_SIZE = 16

    DEFAULT_SEARCH_LIMIT = 5
    MAX_SEARCH_LIMIT = 10
    MAX_SEARCH_CONTENT_CHARS = 1500

    def __init__(self):
        self.kuma = KumaService()

    def check_access(self, user, workspace: Workspace):
        if not WorkspaceUser.objects.filter(workspace=workspace, user=user).exists():
            raise UserNotInWorkspace()

    # ------------------------------------------------------------------
    # Workspace memory facts
    # ------------------------------------------------------------------

    def list_memories(self, workspace: Workspace) -> List[AssistantMemory]:
        return list(
            AssistantMemory.objects.filter(workspace=workspace).order_by("id")
        )

    def add_memory(
        self,
        workspace: Workspace,
        user,
        content: str,
        source: str = AssistantMemory.SOURCE_MANUAL,
    ) -> AssistantMemory:
        if user is not None:
            self.check_access(user, workspace)
        normalized = " ".join(str(content or "").split())
        if not normalized:
            raise KumaMemoryValidationError("The memory content cannot be empty.")
        normalized = normalized[: self.MAX_MEMORY_CONTENT_CHARS]
        source = (str(source or AssistantMemory.SOURCE_MANUAL).strip() or "manual")[
            :32
        ]
        return AssistantMemory.objects.create(
            workspace=workspace,
            user=user,
            content=normalized,
            source=source,
        )

    def delete_memory(self, memory: AssistantMemory):
        memory.delete()

    def get_memory_for_user(self, user, memory_id: int) -> AssistantMemory:
        try:
            memory = AssistantMemory.objects.select_related("workspace").get(
                id=memory_id
            )
        except AssistantMemory.DoesNotExist:
            raise KumaMemoryNotFound()
        if not WorkspaceUser.objects.filter(
            workspace=memory.workspace, user=user
        ).exists():
            raise KumaMemoryNotFound()
        return memory

    def delete_memory_for_user(self, user, memory_id: int):
        self.delete_memory(self.get_memory_for_user(user, memory_id))

    def _sanitize_fact(self, content: str) -> str:
        text = "".join(
            character if character.isprintable() else " "
            for character in str(content or "")
        )
        text = " ".join(text.split())
        if len(text) > self.MAX_FACT_CHARS:
            text = text[: self.MAX_FACT_CHARS - 3].rstrip() + "..."
        return text

    def get_memory_prompt_text(self, workspace: Workspace) -> str:
        """
        Formats the workspace memory facts for the Kuma system prompt, limited
        to a reasonable number of facts and characters. Returns an empty string
        when the memory table is unavailable or empty.
        """

        try:
            memories = AssistantMemory.objects.filter(workspace=workspace).order_by(
                "id"
            )[: self.MAX_PROMPT_FACTS]
        except Exception:
            logger.debug("Could not read the Kuma workspace memory.", exc_info=True)
            return ""
        lines: List[str] = []
        total = 0
        for memory in memories:
            fact = self._sanitize_fact(memory.content)
            if not fact:
                continue
            line = f"- {fact}"
            if total + len(line) + 1 > self.MAX_PROMPT_CHARS:
                break
            lines.append(line)
            total += len(line) + 1
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Uploaded documents and pgvector search
    # ------------------------------------------------------------------

    def _ensure_document_schema(self):
        table = AssistantDocumentChunk._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            cursor.execute(
                f"ALTER TABLE {table} "
                "ADD COLUMN IF NOT EXISTS embedding_vec vector(768);"
            )

    def sanitize_document_name(self, filename: str) -> str:
        name = str(filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
        name = "".join(
            character for character in name if character.isprintable()
        ).strip()
        if not name or name in (".", ".."):
            raise KumaDocumentValidationError("The document name is invalid.")
        return name[: self.MAX_DOCUMENT_NAME_LENGTH]

    def split_into_chunks(self, content: str) -> List[str]:
        content = (
            str(content or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        )
        if not content:
            return []
        chunks: List[str] = []
        step = max(1, self.CHUNK_SIZE - self.CHUNK_OVERLAP)
        start = 0
        length = len(content)
        while start < length:
            piece = content[start : start + self.CHUNK_SIZE].strip()
            if piece:
                chunks.append(piece)
            if start + self.CHUNK_SIZE >= length:
                break
            start += step
        return chunks

    def decode_document_upload(self, filename: str, data: bytes) -> Tuple[str, str]:
        """
        Validates an uploaded text file and returns its sanitized name and
        decoded text content.
        """

        name = self.sanitize_document_name(filename)
        if not name.lower().endswith(self.ALLOWED_DOCUMENT_EXTENSIONS):
            raise KumaDocumentValidationError(
                "Only text documents (.txt, .md, .markdown, .csv, .json, .log) "
                "are supported."
            )
        if not data:
            raise KumaDocumentValidationError("The uploaded file is empty.")
        if len(data) > self.MAX_UPLOAD_BYTES:
            raise KumaDocumentValidationError(
                "The uploaded file is too large (maximum 300 KB)."
            )
        try:
            content = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = data.decode("latin-1")
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        if not content.strip():
            raise KumaDocumentValidationError("The uploaded document is empty.")
        if len(content) > self.MAX_DOCUMENT_CONTENT_CHARS:
            raise KumaDocumentValidationError(
                "The document is too large (maximum 200 KB of text)."
            )
        return name, content

    def list_documents(self, workspace: Workspace) -> QuerySet:
        return (
            AssistantDocument.objects.filter(workspace=workspace)
            .annotate(chunks_count=Count("chunks"))
            .order_by("-created_on", "-id")
        )

    def add_document(
        self, workspace: Workspace, user, name: str, content: str
    ) -> AssistantDocument:
        """
        Creates an uploaded document, chunks its content and indexes every
        chunk in pgvector. Embeddings are computed before writing anything so
        that an unavailable embedding model never leaves a partial document.
        """

        if user is not None:
            self.check_access(user, workspace)
        name = self.sanitize_document_name(name)
        content = (
            str(content or "").replace("\r\n", "\n").replace("\r", "\n")
        )
        if not content.strip():
            raise KumaDocumentValidationError("The document content cannot be empty.")
        if len(content) > self.MAX_DOCUMENT_CONTENT_CHARS:
            raise KumaDocumentValidationError(
                "The document is too large (maximum 200 KB of text)."
            )
        chunks = self.split_into_chunks(content)
        if not chunks:
            raise KumaDocumentValidationError("The document content cannot be empty.")

        vectors: List[List[float]] = []
        for start in range(0, len(chunks), self.EMBED_BATCH_SIZE):
            batch = chunks[start : start + self.EMBED_BATCH_SIZE]
            embeddings = self.kuma._embed_texts(workspace, batch)
            if len(embeddings) != len(batch):
                raise KumaProviderError(
                    "The embedding provider returned an unexpected number of vectors."
                )
            vectors.extend(embeddings)

        self._ensure_document_schema()
        chunk_table = AssistantDocumentChunk._meta.db_table
        with transaction.atomic():
            document = AssistantDocument.objects.create(
                workspace=workspace, user=user, name=name, content=content
            )
            created = AssistantDocumentChunk.objects.bulk_create(
                [
                    AssistantDocumentChunk(
                        document=document,
                        chunk_index=index,
                        content=chunk,
                    )
                    for index, chunk in enumerate(chunks)
                ]
            )
            with connection.cursor() as cursor:
                for chunk, vector in zip(created, vectors):
                    cursor.execute(
                        f"UPDATE {chunk_table} SET embedding_vec = %s::vector "  # noqa: S608
                        "WHERE id = %s",
                        (self.kuma._vector_literal(vector), chunk.id),
                    )
        return document

    def delete_document(self, document: AssistantDocument):
        document.delete()

    def get_document_for_user(self, user, document_id: int) -> AssistantDocument:
        try:
            document = AssistantDocument.objects.select_related("workspace").get(
                id=document_id
            )
        except AssistantDocument.DoesNotExist:
            raise KumaDocumentNotFound()
        if not WorkspaceUser.objects.filter(
            workspace=document.workspace, user=user
        ).exists():
            raise KumaDocumentNotFound()
        return document

    def delete_document_for_user(self, user, document_id: int):
        self.delete_document(self.get_document_for_user(user, document_id))

    def search_documents(
        self, workspace: Workspace, query: str, limit: int = 5
    ) -> list:
        query = " ".join(str(query or "").split())
        if not query:
            raise KumaMemoryValidationError("The query cannot be empty.")
        limit = max(
            1,
            min(int(limit or self.DEFAULT_SEARCH_LIMIT), self.MAX_SEARCH_LIMIT),
        )
        if not AssistantDocument.objects.filter(workspace=workspace).exists():
            return []
        self._ensure_document_schema()
        vector = self.kuma._embed_query(workspace, query)
        chunk_table = AssistantDocumentChunk._meta.db_table
        document_table = AssistantDocument._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT d.id, d.name, c.chunk_index, c.content, "  # noqa: S608
                "c.embedding_vec <=> %s::vector AS distance "
                f"FROM {chunk_table} c "
                f"INNER JOIN {document_table} d ON d.id = c.document_id "
                "WHERE d.workspace_id = %s AND c.embedding_vec IS NOT NULL "
                "ORDER BY distance LIMIT %s",
                [self.kuma._vector_literal(vector), workspace.id, limit],
            )
            rows = cursor.fetchall()
        return [
            {
                "document_id": row[0],
                "name": row[1],
                "chunk_index": row[2],
                "content": row[3][: self.MAX_SEARCH_CONTENT_CHARS],
                "score": round(1 - float(row[4]), 4),
            }
            for row in rows
        ]
