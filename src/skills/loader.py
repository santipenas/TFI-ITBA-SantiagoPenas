"""Cargador dinámico de archivos SKILL.md para inyección de SOPs en los agentes."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger("skills.loader")

SKILLS_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class LoadedSkill:
    """Representa un Skill cargado desde disco (metadatos + contenido SOP)."""

    name: str
    description: str
    version: str
    body: str
    path: Path


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    """Separa el frontmatter YAML simple (entre '---') del cuerpo Markdown."""
    stripped = raw_text.lstrip()
    if not stripped.startswith("---"):
        return {}, raw_text.strip()

    parts = stripped.split("---", 2)
    if len(parts) < 3:
        return {}, raw_text.strip()

    frontmatter_block = parts[1].strip()
    body = parts[2].strip()

    metadata: dict[str, str] = {}
    for line in frontmatter_block.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip()] = value.strip().strip('"').strip("'")

    return metadata, body


@lru_cache(maxsize=16)
def load_skill(skill_name: str) -> LoadedSkill:
    """Carga y cachea un archivo SKILL.md desde src/skills/<skill_name>/SKILL.md.

    Args:
        skill_name: Nombre del directorio del skill (ej. 'technical-setup-strategy').

    Returns:
        LoadedSkill con metadatos y cuerpo Markdown del SOP.

    Raises:
        FileNotFoundError: Si el archivo SKILL.md no existe.
    """
    skill_path = SKILLS_DIR / skill_name / "SKILL.md"
    if not skill_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo SKILL.md para '{skill_name}' en {skill_path}")

    raw_text = skill_path.read_text(encoding="utf-8")
    metadata, body = _parse_frontmatter(raw_text)

    loaded = LoadedSkill(
        name=metadata.get("name", skill_name),
        description=metadata.get("description", ""),
        version=metadata.get("version", "1.0.0"),
        body=body,
        path=skill_path,
    )
    logger.info("Skill '%s' v%s cargado desde %s", loaded.name, loaded.version, skill_path.name)
    return loaded


def load_skill_body(skill_name: str) -> str:
    """Retorna únicamente el cuerpo Markdown del SOP para inyectar en prompts."""
    return load_skill(skill_name).body


def list_available_skills() -> list[str]:
    """Lista los nombres de los skills disponibles en src/skills/."""
    return sorted(
        p.name for p in SKILLS_DIR.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()
    )
