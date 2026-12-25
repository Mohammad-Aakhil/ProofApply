"""All settings in one place, read from environment variables (and .env)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]  # the project folder
load_dotenv(ROOT / ".env")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # harmless Windows warning


@dataclass(frozen=True)
class Settings:
    demo_mode: bool
    api_key: str
    model: str
    fallback_model: str
    embeddings: str  # "fastembed" (real) or "keyword" (tiny offline stand-in for tests)
    data_dir: Path
    output_dir: Path
    model_cache: Path  # downloaded embedding model (about 70 MB, fetched on first real run)
    profile_path: Path


def load_settings() -> Settings:
    data_dir = Path(os.getenv("APP_DATA_DIR", ROOT / "data"))
    output_dir = Path(os.getenv("APP_OUTPUT_DIR", ROOT / "output"))
    # Your own profile wins over the made-up sample, if you created it.
    my_profile = ROOT / "my_profile.json"
    profile = Path(os.getenv("PROFILE_PATH", my_profile if my_profile.exists() else ROOT / "sample_profile.json"))
    return Settings(
        demo_mode=os.getenv("DEMO_MODE", "0") == "1",
        api_key=os.getenv("OPENROUTER_API_KEY", ""),
        model=os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3.5-super-vl:free"),
        fallback_model=os.getenv("OPENROUTER_FALLBACK_MODEL", "google/gemma-4-31b-it:free"),
        embeddings=os.getenv("EMBEDDINGS", "fastembed"),
        data_dir=data_dir,
        output_dir=output_dir,
        model_cache=Path(os.getenv("MODEL_CACHE", ROOT / "data" / "models")),
        profile_path=profile,
    )
