"""환경변수 설정. 값이 잘못되면 시작할 때 바로 멈춘다."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _int(name, default, lo, hi):
    raw = os.environ.get(name, str(default))
    try:
        v = int(raw)
    except ValueError:
        raise SystemExit(f"{name} 은 정수여야 합니다: {raw!r}") from None
    if not lo <= v <= hi:
        raise SystemExit(f"{name} 은 {lo}~{hi} 사이여야 합니다: {v}")
    return v


def _bool(name, default=False):
    return os.environ.get(name, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


def _list(name, default):
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("OPIS_DATA", str(Path.home() / "opis_web_data"))).expanduser())
    profiles_dir: Path = field(default_factory=lambda: Path(os.environ.get("OPIS_PROFILES", str(ROOT / "profiles"))).expanduser())
    # 화면에서 고를 수 있는 모델. 첫 번째가 기본값
    models: list = field(default_factory=lambda: _list("OPIS_MODELS", "qwen3-8b-llama"))
    host: str = field(default_factory=lambda: os.environ.get("OPIS_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _int("OPIS_PORT", 8770, 1, 65535))
    allowed_hosts: list = field(default_factory=lambda: _list("OPIS_ALLOWED_HOSTS", "127.0.0.1,localhost"))
    https: bool = field(default_factory=lambda: _bool("OPIS_HTTPS"))  # HTTPS 프록시 뒤에서 실행할 때 1
    max_upload_mb: int = field(default_factory=lambda: _int("OPIS_MAX_UPLOAD_MB", 50, 1, 1000))
    max_pages: int = field(default_factory=lambda: _int("OPIS_MAX_PAGES", 300, 1, 5000))
    tool_timeout: int = field(default_factory=lambda: _int("OPIS_TOOL_TIMEOUT", 120, 1, 3600))
    ocr: bool = field(default_factory=lambda: _bool("OPIS_OCR", True))
    session_hours: int = field(default_factory=lambda: _int("OPIS_SESSION_HOURS", 12, 1, 168))
    idle_minutes: int = field(default_factory=lambda: _int("OPIS_IDLE_MINUTES", 120, 5, 10080))
    retry_waits: tuple = (2, 10, 30)  # 모델 서버가 끊겼을 때 다시 시도하는 간격(초)

    @property
    def db_path(self):
        return self.data_dir / "opis.db"

    @property
    def files_dir(self):
        return self.data_dir / "files"

    def prepare(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(exist_ok=True)
        if os.name == "posix":
            os.chmod(self.data_dir, 0o700)
        return self

    def check_exposure(self):
        """암호화되지 않은 주소를 사내망에 그대로 여는 실수를 막는다."""
        if self.host not in ("127.0.0.1", "::1", "localhost") and not self.https:
            raise SystemExit("OPIS_HOST 를 외부에 열려면 HTTPS 프록시를 앞에 두고 OPIS_HTTPS=1 로 실행하세요. 비밀번호와 보고서가 암호화되지 않은 채 전송됩니다.")
