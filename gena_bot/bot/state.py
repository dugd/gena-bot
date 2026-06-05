from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gena_bot.translation import TranslatedDocument, TranslationWarning


@dataclass(frozen=True)
class BotJobState:
    job_id: str
    chat_id: int
    source_path: Path
    source_hash: str
    english_document: TranslatedDocument
    english_pdf_path: Path
    english_warnings: list[TranslationWarning]
    created_at: float
    updated_at: float
    ukrainian_document: TranslatedDocument | None = None
    ukrainian_pdf_path: Path | None = None
    ukrainian_warnings: list[TranslationWarning] | None = None


class JsonBotStateStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load_jobs(self) -> list[BotJobState]:
        if not self.path.exists():
            return []

        try:
            with self.path.open("r", encoding="utf-8") as file:
                payload = json.load(file)
        except (OSError, json.JSONDecodeError):
            return []

        jobs = payload.get("jobs", [])
        if not isinstance(jobs, list):
            return []
        parsed_jobs: list[BotJobState] = []
        for job in jobs:
            if not isinstance(job, dict):
                continue
            try:
                parsed_jobs.append(_job_from_json(job))
            except (KeyError, TypeError, ValueError):
                continue
        return parsed_jobs

    def save_jobs(self, jobs: list[BotJobState]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "jobs": [_job_to_json(job) for job in jobs]}
        tmp_path = self.path.with_name(f"{self.path.name}.tmp")
        with tmp_path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write("\n")
        tmp_path.replace(self.path)


def _job_to_json(job: BotJobState) -> dict[str, Any]:
    return {
        "job_id": job.job_id,
        "chat_id": job.chat_id,
        "source_path": str(job.source_path),
        "source_hash": job.source_hash,
        "english_document": _document_to_json(job.english_document),
        "english_pdf_path": str(job.english_pdf_path),
        "english_warnings": [_warning_to_json(warning) for warning in job.english_warnings],
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "ukrainian_document": (
            _document_to_json(job.ukrainian_document)
            if job.ukrainian_document is not None
            else None
        ),
        "ukrainian_pdf_path": (
            str(job.ukrainian_pdf_path) if job.ukrainian_pdf_path is not None else None
        ),
        "ukrainian_warnings": [
            _warning_to_json(warning) for warning in job.ukrainian_warnings or []
        ],
    }


def _job_from_json(payload: dict[str, Any]) -> BotJobState:
    ukrainian_document = payload.get("ukrainian_document")
    ukrainian_pdf_path = payload.get("ukrainian_pdf_path")
    return BotJobState(
        job_id=str(payload["job_id"]),
        chat_id=int(payload["chat_id"]),
        source_path=Path(str(payload["source_path"])),
        source_hash=str(payload["source_hash"]),
        english_document=_document_from_json(payload["english_document"]),
        english_pdf_path=Path(str(payload["english_pdf_path"])),
        english_warnings=[
            _warning_from_json(warning)
            for warning in payload.get("english_warnings", [])
            if isinstance(warning, dict)
        ],
        created_at=float(payload["created_at"]),
        updated_at=float(payload["updated_at"]),
        ukrainian_document=(
            _document_from_json(ukrainian_document)
            if isinstance(ukrainian_document, dict)
            else None
        ),
        ukrainian_pdf_path=(
            Path(str(ukrainian_pdf_path)) if ukrainian_pdf_path else None
        ),
        ukrainian_warnings=[
            _warning_from_json(warning)
            for warning in payload.get("ukrainian_warnings", [])
            if isinstance(warning, dict)
        ],
    )


def _document_to_json(document: TranslatedDocument) -> dict[str, Any]:
    return {
        "title": document.title,
        "language": document.language,
        "paragraphs": document.paragraphs,
    }


def _document_from_json(payload: dict[str, Any]) -> TranslatedDocument:
    return TranslatedDocument(
        title=str(payload["title"]),
        language=str(payload["language"]),
        paragraphs=[str(paragraph) for paragraph in payload["paragraphs"]],
    )


def _warning_to_json(warning: TranslationWarning) -> dict[str, Any]:
    return {
        "language": warning.language,
        "message": warning.message,
    }


def _warning_from_json(payload: dict[str, Any]) -> TranslationWarning:
    return TranslationWarning(
        language=str(payload["language"]),
        message=str(payload["message"]),
    )
