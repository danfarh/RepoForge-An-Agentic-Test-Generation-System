from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from src.core.models import GeneratedFile
from src.security.guards import SafePathTool


class ZipExporterTool:
    def __init__(self, safe_paths: SafePathTool | None = None) -> None:
        self.safe_paths = safe_paths or SafePathTool()

    def write_generated_files(self, repo_path: str | Path, files: list[GeneratedFile]) -> list[Path]:
        repo = Path(repo_path).resolve()
        written: list[Path] = []
        for file in files:
            safe_rel = self.safe_paths.validate_generated_test_path(file.path)
            destination = self.safe_paths.safe_join(repo, safe_rel)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(file.content, encoding="utf-8")
            written.append(destination)
        return written

    def export_zip(self, repo_path: str | Path, files: list[GeneratedFile],
                   zip_name: str = "generated_tests.zip") -> Path:
        repo = Path(repo_path).resolve()
        zip_path = self.safe_paths.safe_join(repo, zip_name)
        with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
            for file in files:
                safe_rel = self.safe_paths.validate_generated_test_path(file.path)
                source = self.safe_paths.safe_join(repo, safe_rel)
                if source.exists():
                    archive.write(source, arcname=safe_rel)
                else:
                    archive.writestr(safe_rel, file.content)
        return zip_path
