import hashlib
import json
from enum import StrEnum
from dataclasses import dataclass, field
from pathlib import Path

CONFIG = "deck.json"


class Order(StrEnum):
    WORDS = "words"
    LEVELS = "levels"


def stable_id(name: str) -> int:
    return int(hashlib.sha256(name.encode()).hexdigest()[:12], 16) % (1 << 40) + (1 << 30)


@dataclass(frozen=True)
class NT2LexSource:
    min_zipf: float
    tag: str | None = None


@dataclass(frozen=True)
class ListSource:
    file: str
    tag: str | None = None


@dataclass(frozen=True)
class Deck:
    directory: Path
    name: str
    tag_prefix: str
    media_prefix: str
    package: str
    description: tuple[str, ...]
    model_id: int
    guid_namespace: str | None = None
    repository: str | None = None
    complements: tuple[Path, ...] = ()
    nt2lex: NT2LexSource | None = None
    lists: tuple[ListSource, ...] = field(default_factory=tuple)
    order: Order = Order.WORDS

    @classmethod
    def load(cls, directory: Path) -> "Deck":
        config = json.loads((directory / CONFIG).read_text(encoding="utf-8"))
        sources = config.get("sources", {})
        return cls(
            directory=directory,
            name=config["name"],
            tag_prefix=config["tag_prefix"],
            media_prefix=config["media_prefix"],
            package=config["package"],
            description=tuple(config["description"]),
            model_id=config.get("model_id", stable_id(f"{config['name']} note type")),
            guid_namespace=config.get("guid_namespace", config["name"]),
            repository=config.get("repository"),
            complements=tuple(Path(path) for path in config.get("complements", [])),
            nt2lex=NT2LexSource(**sources["nt2lex"]) if "nt2lex" in sources else None,
            lists=tuple(ListSource(**source) for source in sources.get("lists", [])),
            order=Order(config.get("order", Order.WORDS)),
        )
