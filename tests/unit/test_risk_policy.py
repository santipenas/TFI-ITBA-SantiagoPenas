"""Tests unitarios para el motor determinista de riesgo (RiskPolicyService)."""

from datetime import UTC, datetime

from src.contracts.models import AccountSummary, DataProvenance, OrderItem, PositionItem
from src.contracts.trade_schemas import TradeProposalDraft
from src.services.risk_policy_service import RiskPolicyService


def _create_mock_account(
    equity: float = 100000.0,
    cash: float = 80000.0,
    blocked: bool = False,
    open_positions: list[PositionItem] | None = None,
    open_orders: list[OrderItem] | None = None,
) -> AccountSummary:
    return AccountSummary(
        equity=equity,
        cash=cash,
        buying_power=equity * 2,
        portfolio_value=equity,
        open_positions=open_positions or [],
        open_orders=open_orders or [],
        is_trading_blocked=blocked,
        provenance=DataProvenance(
            source_name="Mock Account",
            data_quality="LIVE",
            timestamp_utc=datetime.now(UTC).isoformat(),
        ),
    )


def test_risk_policy_approves_valid_trade():
    """Una orden con SL adecuado y buen ratio R/B debe ser aprobada y dimensionada."""
    service = RiskPolicyService()
    account = _create_mock_account(equity=50000.0, cash=40000.0)

    # 2% de 50,000 = 1,000 USD riesgo máximo
    # Entrada = 100, SL = 95 -> Distancia = 5 USD
    # Cantidad calculada = 1000 / 5 = 200 acciones
    # Valor posición = 200 * 100 = 20,000 USD (40% de 50k -> excede el 10% max)
    # Exposición máxima 10% de 50,000 = 5,000 USD -> Ajusta a 50 acciones (5,000 USD)
    draft = TradeProposalDraft(
        ticker="AAPL",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=95.0,
        suggested_take_profit=115.0,  # TP distancia = 15 -> R/B = 3.0
        thesis_summary="Setup sólido.",
    )

    result = service.evaluate_proposal(draft, account, risk_profile="MODERATE")
    assert result.is_approved is True
    assert result.adjusted_qty == 50  # Limitado por el 10% de concentración
    assert result.position_value_usd == 5000.0
    assert result.position_percentage_equity == 10.0


def test_risk_policy_rejects_sl_too_close():
    """Debe rechazar la orden si la distancia al Stop-Loss es menor al 0.5%."""
    service = RiskPolicyService(min_sl_distance_pct=0.005)
    account = _create_mock_account()

    # Entrada = 100.0, SL = 99.8 -> Distancia = 0.2% (< 0.5%)
    draft = TradeProposalDraft(
        ticker="MSFT",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=99.8,
        suggested_take_profit=110.0,
        thesis_summary="Stop demasiado ajustado.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is False
    assert any("menor al mínimo de seguridad" in r for r in result.rejection_reasons)


def test_risk_policy_rejects_low_risk_reward_ratio():
    """Debe rechazar la orden si el ratio R/B es inferior a 1.5:1."""
    service = RiskPolicyService(min_risk_reward_ratio=1.5)
    account = _create_mock_account()

    # Entrada = 100.0, SL = 90.0 (distancia = 10), TP = 105.0 (distancia = 5) -> R/B = 0.5
    draft = TradeProposalDraft(
        ticker="NVDA",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=90.0,
        suggested_take_profit=105.0,
        thesis_summary="Ratio pobre.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is False
    assert any("Riesgo/Beneficio" in r for r in result.rejection_reasons)


def test_risk_policy_rejects_blocked_account():
    """Debe rechazar cualquier orden si la cuenta del broker está bloqueada."""
    service = RiskPolicyService()
    account = _create_mock_account(blocked=True)

    draft = TradeProposalDraft(
        ticker="SPY",
        side="BUY",
        suggested_entry_price=500.0,
        suggested_stop_loss=490.0,
        suggested_take_profit=520.0,
        thesis_summary="Cuenta bloqueada.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is False
    assert any("bloqueada" in r for r in result.rejection_reasons)


def test_risk_policy_caps_accumulated_exposure_with_existing_position():
    """Si ya existe una posición parcial del mismo activo, solo autoriza el cupo remanente hasta el 10%."""
    service = RiskPolicyService()
    # Equity = 100,000 -> Límite 10% = 10,000 USD
    # Posición existente en AAPL: 70 acciones a $100 = $7,000 USD (7% del equity)
    # Cupo remanente = $3,000 USD -> máximo 30 acciones nuevas a $100
    existing_pos = PositionItem(
        symbol="AAPL",
        qty=70.0,
        side="long",
        avg_entry_price=98.0,
        current_price=100.0,
        unrealized_pl=140.0,
        unrealized_plpc=0.02,
    )
    account = _create_mock_account(equity=100000.0, cash=80000.0, open_positions=[existing_pos])

    draft = TradeProposalDraft(
        ticker="AAPL",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=95.0,
        suggested_take_profit=115.0,
        thesis_summary="Ampliación parcial de posición.",
    )

    result = service.evaluate_proposal(draft, account, risk_profile="MODERATE")
    assert result.is_approved is True
    assert result.adjusted_qty == 30
    assert result.position_value_usd == 3000.0
    assert result.position_percentage_equity == 3.0


def test_risk_policy_rejects_when_accumulated_exposure_already_at_limit():
    """Si las posiciones existentes ya alcanzan o superan el 10% del equity, debe rechazar la nueva orden."""
    service = RiskPolicyService()
    # Equity = 100,000 -> Límite 10% = 10,000 USD
    # Posición existente en NVDA: 100 acciones a $105 = $10,500 USD (10.5%)
    existing_pos = PositionItem(
        symbol="NVDA",
        qty=100.0,
        side="long",
        avg_entry_price=100.0,
        current_price=105.0,
        unrealized_pl=500.0,
        unrealized_plpc=0.05,
    )
    account = _create_mock_account(equity=100000.0, cash=80000.0, open_positions=[existing_pos])

    draft = TradeProposalDraft(
        ticker="NVDA",
        side="BUY",
        suggested_entry_price=105.0,
        suggested_stop_loss=100.0,
        suggested_take_profit=120.0,
        thesis_summary="Intento de sobreconcentración.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is False
    assert result.adjusted_qty == 0
    assert any("Exposición acumulada máxima" in r for r in result.rejection_reasons)


def test_risk_policy_counts_pending_orders_in_accumulated_exposure():
    """Las órdenes pendientes del mismo activo también deben computar dentro del tope acumulado del 10%."""
    service = RiskPolicyService()
    pending_order = OrderItem(
        id="ord-1",
        symbol="MSFT",
        qty=60.0,
        side="buy",
        order_type="market",
        status="accepted",
    )
    # 60 * $100 = $6,000 USD pendientes en MSFT -> cupo remanente $4,000 (40 acciones)
    account = _create_mock_account(equity=100000.0, cash=80000.0, open_orders=[pending_order])

    draft = TradeProposalDraft(
        ticker="MSFT",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=95.0,
        suggested_take_profit=115.0,
        thesis_summary="Segunda orden sobre mismo ticker.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is True
    assert result.adjusted_qty == 40
    assert result.position_value_usd == 4000.0


def test_risk_policy_rejects_when_max_pending_orders_reached():
    """Debe rechazar nuevas órdenes si ya existen 3 o más órdenes pendientes en Alpaca (Regla 4 SOP)."""
    service = RiskPolicyService(max_pending_orders=3)
    pending_orders = [
        OrderItem(id=f"ord-{i}", symbol=sym, qty=10.0, side="buy", order_type="market", status="accepted")
        for i, sym in enumerate(["AAPL", "MSFT", "GOOGL"], start=1)
    ]
    account = _create_mock_account(equity=100000.0, cash=80000.0, open_orders=pending_orders)

    draft = TradeProposalDraft(
        ticker="NVDA",
        side="BUY",
        suggested_entry_price=100.0,
        suggested_stop_loss=95.0,
        suggested_take_profit=115.0,
        thesis_summary="Cuarta orden simultánea.",
    )

    result = service.evaluate_proposal(draft, account)
    assert result.is_approved is False
    assert any("límite máximo de órdenes pendientes" in r for r in result.rejection_reasons)
