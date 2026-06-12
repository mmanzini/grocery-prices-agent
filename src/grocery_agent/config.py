from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

DEFAULT_CONFIG_NAMES = ("config.yaml", "config.yml")


class TodoistSourceConfig(BaseModel):
    project: str = "Grocery list"
    token_env: str = "TODOIST_API_TOKEN"


class TextfileSourceConfig(BaseModel):
    path: str = "basket.txt"


class SourceConfig(BaseModel):
    type: str = "textfile"
    todoist: TodoistSourceConfig = Field(default_factory=TodoistSourceConfig)
    textfile: TextfileSourceConfig = Field(default_factory=TextfileSourceConfig)


class Exclusion(BaseModel):
    match: str
    reason: str = "excluded"

    @field_validator("match")
    @classmethod
    def _valid_regex(cls, v: str) -> str:
        re.compile(v, re.IGNORECASE)
        return v


class LanguageConfig(BaseModel):
    list: str = "en"
    shops: str = "nl"


class Config(BaseModel):
    shops: list[str] = Field(default_factory=lambda: ["ah", "dekamarkt", "jumbo"])
    source: SourceConfig = Field(default_factory=SourceConfig)
    language: LanguageConfig = Field(default_factory=LanguageConfig)
    exclusions: list[Exclusion] = Field(default_factory=list)
    aliases_file: str = "aliases.yaml"
    cache_ttl_hours: int = 6

    # resolved at load time; not part of the YAML
    base_dir: Path = Field(default_factory=Path.cwd, exclude=True)

    def aliases(self) -> dict[str, list[str]]:
        """Alias map: list item -> one or more catalogue search queries.
        A YAML string value is one query; a YAML list expands the item
        into several products, each priced separately."""
        path = Path(self.aliases_file)
        if not path.is_absolute():
            path = self.base_dir / path
        if not path.exists():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        out: dict[str, list[str]] = {}
        for k, v in data.items():
            targets = v if isinstance(v, list) else [v]
            out[str(k).strip().lower()] = [str(t) for t in targets if str(t).strip()]
        return out


def load_dotenv(base_dir: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines) so the Todoist token can live
    next to config.yaml instead of the shell profile. Never overrides
    variables already set in the environment."""
    import os

    env_path = base_dir / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value


def find_config(start: Path | None = None) -> Path | None:
    base = start or Path.cwd()
    for d in (base, *base.parents):
        for name in DEFAULT_CONFIG_NAMES:
            p = d / name
            if p.exists():
                return p
    return None


def load_config(path: str | Path | None = None) -> Config:
    if path is None:
        found = find_config()
        if found is None:
            return Config()
        path = found
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    cfg = Config.model_validate(data)
    cfg.base_dir = p.parent.resolve()
    load_dotenv(cfg.base_dir)
    return cfg
