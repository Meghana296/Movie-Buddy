"""Phase 0 setup smoke tests for Movie Buddy."""

import importlib.metadata
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_project_structure_exists() -> None:
    assert (PROJECT_ROOT / "src").is_dir()
    assert (PROJECT_ROOT / "scripts").is_dir()
    assert (PROJECT_ROOT / "tests").is_dir()
    assert (PROJECT_ROOT / "docs").is_dir()
    assert (PROJECT_ROOT / "requirements.txt").is_file()
    assert (PROJECT_ROOT / ".gitignore").is_file()
    assert (PROJECT_ROOT / ".env.example").is_file()
    assert (PROJECT_ROOT / "runtime.txt").is_file()


def test_dataset_file_exists_case_safe() -> None:
    data_dir = PROJECT_ROOT / "Data"
    assert data_dir.is_dir()
    assert (data_dir / "movie_buddy_starter_3000.xlsx").is_file()


def test_dotenv_loads_without_error() -> None:
    env_path = PROJECT_ROOT / ".env"
    assert env_path.is_file()
    load_dotenv(dotenv_path=env_path, override=False)
    assert "GROQ_API_KEY" in os.environ or env_path.read_text(encoding="utf-8").find("GROQ_API_KEY") != -1


def test_free_stack_imports_and_no_pytorch() -> None:
    import chromadb  # noqa: F401
    import fastapi  # noqa: F401
    import fastembed  # noqa: F401
    import groq  # noqa: F401
    import openpyxl  # noqa: F401
    import uvicorn  # noqa: F401

    installed = {dist.metadata["Name"].lower() for dist in importlib.metadata.distributions() if dist.metadata.get("Name")}
    assert "torch" not in installed, "PyTorch must not be installed"
    assert "sentence-transformers" not in installed, "sentence-transformers must not be installed"
