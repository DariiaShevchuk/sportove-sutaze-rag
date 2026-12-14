"""Stiahne modely z aktuálneho nastavenia pomocou nainštalovanej Ollama."""
from pathlib import Path
import shutil
import subprocess
from sport_rag.config import Settings


def main():
    binary = shutil.which("ollama")
    if not binary:
        raise SystemExit("Najprv nainštalujte a spustite Ollama: https://ollama.com/download")
    settings = Settings.load(Path(__file__).resolve().parent)
    for model in dict.fromkeys([settings.generation_model, settings.embedding_model]):
        print("Sťahujem model: " + model, flush=True)
        subprocess.run([binary, "pull", model], check=True)


if __name__ == "__main__":
    main()
