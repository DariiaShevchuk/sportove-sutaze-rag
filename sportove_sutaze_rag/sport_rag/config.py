from dataclasses import asdict, dataclass, fields
import json
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class Settings:
    ollama_url: str = "http://127.0.0.1:11434"
    generation_model: str = "qwen3:4b"
    embedding_model: str = "embeddinggemma"
    chunk_size: int = 1400
    chunk_overlap: int = 200
    top_k: int = 6
    context_characters: int = 14000
    timeout_seconds: int = 240
    answer_tokens: int = 900
    context_tokens: int = 8192
    embedding_batch_size: int = 16

    def validate(self):
        address = urlparse(self.ollama_url)
        if address.scheme not in {"http", "https"} or not address.hostname:
            raise ValueError("Adresa Ollama musí byť platná http alebo https adresa.")
        if address.username or address.password or address.query or address.fragment:
            raise ValueError("Adresa Ollama nemá obsahovať heslo, parametre ani fragment.")
        if not all(isinstance(name, str) and name.strip() and len(name) <= 200
                   for name in (self.generation_model, self.embedding_model)):
            raise ValueError("Zadajte názvy oboch modelov.")
        for name in ["chunk_size", "chunk_overlap", "top_k", "context_characters",
                     "timeout_seconds", "answer_tokens", "context_tokens", "embedding_batch_size"]:
            if not isinstance(getattr(self, name), int):
                raise ValueError(f"Nastavenie {name} musí byť celé číslo.")
        if not 600 <= self.chunk_size <= 2200 or not 0 <= self.chunk_overlap < self.chunk_size // 2:
            raise ValueError("Neplatná veľkosť alebo prekrytie úryvkov.")
        if not 1 <= self.top_k <= 12 or not 1 <= self.embedding_batch_size <= 64:
            raise ValueError("Neplatný počet úryvkov alebo veľkosť dávky.")
        if not 10 <= self.timeout_seconds <= 1800 or not 128 <= self.answer_tokens <= 4096:
            raise ValueError("Neplatný časový limit alebo dĺžka odpovede.")
        if not 2048 <= self.context_tokens <= 32768 or not 2000 <= self.context_characters <= 30000:
            raise ValueError("Neplatná veľkosť kontextu.")
        return self

    @classmethod
    def load(cls, root: Path):
        path = root / "app_settings.json"
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        accepted = {field.name for field in fields(cls)}
        return cls(**{key: value for key, value in data.items() if key in accepted}).validate()

    def save(self, root: Path):
        self.validate()
        path = root / "app_settings.json"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
