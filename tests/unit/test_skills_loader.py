"""Tests unitarios para el cargador dinámico de archivos SKILL.md."""

import pytest

from src.agents.market_analyst import build_market_analyst_system_prompt
from src.services.risk_policy_service import RiskPolicyService
from src.skills.loader import list_available_skills, load_skill


def test_list_available_skills():
    """Verifica que ambos skills documentados estén descubiertos en src/skills/."""
    skills = list_available_skills()
    assert "technical-setup-strategy" in skills
    assert "risk-management-framework" in skills


def test_load_technical_setup_skill_and_inject_in_analyst_prompt():
    """Verifica que technical-setup-strategy se cargue y forme parte del prompt del analista."""
    skill = load_skill("technical-setup-strategy")
    assert skill.name == "technical-setup-strategy"
    assert "SMA(20)" in skill.body
    assert "ATR" in skill.body

    prompt = build_market_analyst_system_prompt()
    assert "technical-setup-strategy" in prompt or "Estrategia de Configuración Técnica" in prompt
    assert "RSI > 70" in prompt


def test_load_risk_management_skill_in_policy_service():
    """Verifica que risk-management-framework se cargue al inicializar RiskPolicyService."""
    service = RiskPolicyService()
    assert service.policy_skill.name == "risk-management-framework"
    assert "Límite de Órdenes Pendientes" in service.policy_skill.body


def test_load_nonexistent_skill_raises():
    """Debe lanzar FileNotFoundError ante un skill inexistente."""
    with pytest.raises(FileNotFoundError):
        load_skill("skill-que-no-existe")
