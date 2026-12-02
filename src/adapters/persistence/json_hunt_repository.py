from dataclasses import asdict
import json
import os
from pathlib import Path
import re
import tempfile

from src.core.models import HuntSession
from src.core.ports import HuntRepositoryPort


class JsonHuntRepository(HuntRepositoryPort):
    def __init__(self, base_dir: Path | str = Path("data/sessions")) -> None:
        self._base_dir = Path(base_dir)

    def _session_path(self, session_id: str) -> Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", session_id).strip("_")
        if not safe_id:
            raise ValueError("Invalid session_id.")
        return self._base_dir / f"{safe_id}.json"

    def load(self, session_id: str) -> HuntSession | None:
        path = self._session_path(session_id)
        if not path.exists():
            return None

        with path.open("r", encoding="utf-8") as file:
            raw = json.load(file)

        return HuntSession(
            session_id=str(raw["session_id"]),
            attempts=int(raw.get("attempts", 0)),
            elapsed_seconds=float(raw.get("elapsed_seconds", 0.0)),
            created_at=str(raw["created_at"]),
            updated_at=str(raw["updated_at"]),
            status=str(raw.get("status", "IN_PROGRESS")),
            metadata=dict(raw.get("metadata", {})),
        )

    def save(self, session: HuntSession) -> None:
        path = self._session_path(session.session_id)
        path.parent.mkdir(parents=True, exist_ok=True)

        payload = json.dumps(asdict(session), indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.stem}_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(tmp_name, path)
        except Exception:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            raise

    def delete(self, session_id: str) -> None:
        path = self._session_path(session_id)
        if path.exists():
            path.unlink()