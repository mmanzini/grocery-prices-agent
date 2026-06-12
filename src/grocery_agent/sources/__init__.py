from __future__ import annotations

from ..config import Config
from .base import ListSource
from .textfile import TextfileSource
from .todoist import TodoistSource

# To add a list source: implement the ListSource protocol in this package
# and register a builder here. The key is config.yaml's `source.type`.
REGISTRY = {
    "todoist": lambda cfg: TodoistSource(
        project=cfg.source.todoist.project,
        token_env=cfg.source.todoist.token_env,
    ),
    "textfile": lambda cfg: TextfileSource(path=cfg.base_dir / cfg.source.textfile.path),
}


def build_source(cfg: Config) -> ListSource:
    builder = REGISTRY.get(cfg.source.type)
    if builder is None:
        raise KeyError(
            f"Unknown source type: {cfg.source.type!r}. "
            f"Available: {', '.join(sorted(REGISTRY))}"
        )
    return builder(cfg)
