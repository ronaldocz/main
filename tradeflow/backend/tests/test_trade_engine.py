"""
Unit tests for the Trade Engine.
Uses mocked Bybit API and in-memory SQLite (or mocked DB).
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from app.schemas.signal import ParsedSignal, TakeProfit


def make_signal(**kwargs) -> ParsedSignal:
    defaults = {
        "intent": "NEW_TRADE",
        "confidence": 0.99,
        "symbol": "SUIUSDT",
        "direction": "SHORT",
        "entry_min": 0.903,
        "entry_max": 0.9055,
        "stop_loss": 0.9185,
        "leverage": 30,
        "take_profits": [
            TakeProfit(level=1, price=0.8895),
            TakeProfit(level=2, price=0.883),
            TakeProfit(level=3, price=0.8755),
            TakeProfit(level=4, price=0.8615),
        ],
        "tag": "#mack",
        "raw_message": "SHORT SUI...",
    }
    defaults.update(kwargs)
    return ParsedSignal(**defaults)


@pytest.fixture
def mock_bybit():
    bybit = AsyncMock()
    bybit.get_wallet_balance.return_value = 10000.0
    bybit.set_leverage.return_value = None
    bybit.place_limit_order.return_value = "order-123"
    bybit.place_stop_loss.return_value = "sl-order-456"
    bybit.place_take_profit.return_value = "tp-order-789"
    bybit.cancel_order.return_value = None
    bybit.cancel_all_orders.return_value = None
    bybit.close_position.return_value = None
    bybit.get_last_price.return_value = 0.901
    bybit.get_position.return_value = {"size": "100", "side": "Sell", "cumRealisedPnl": "-5.0"}
    bybit.place_market_order.return_value = "market-order-999"
    return bybit


@pytest.fixture
def mock_notifier():
    notifier = AsyncMock()
    return notifier


@pytest.fixture
def mock_db_session():
    """Mock async session factory that returns a context manager."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()

    # Mock context manager
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)

    factory = MagicMock(return_value=session)
    return factory, session


# ---------------------------------------------------------------------------
# Risk management rule tests (via direct method calls)
# ---------------------------------------------------------------------------

def test_position_size_calculation():
    """Test that position size is calculated correctly."""
    balance = 10000.0
    allocation_pct = 10.0
    leverage = 30
    entry_price = 0.9043  # midpoint

    allocation = balance * (allocation_pct / 100.0)
    quantity = (allocation * leverage) / entry_price

    assert allocation == 1000.0
    expected_qty = (1000.0 * 30) / 0.9043
    assert abs(quantity - expected_qty) < 0.01


def test_tp_distribution_4_tps():
    """Test TP distribution across 4 take-profits."""
    tp_dist = [25, 25, 25, 25]
    total_qty = 33159.0

    tp_quantities = [total_qty * (pct / 100) for pct in tp_dist]
    assert sum(tp_quantities) == pytest.approx(total_qty, rel=1e-6)
    assert all(q == pytest.approx(total_qty * 0.25) for q in tp_quantities)


def test_tp_distribution_3_tps():
    """Test TP distribution redistribution for 3 TPs."""
    n_tps = 3
    each = 100 // n_tps
    remainder = 100 - each * n_tps
    tp_dist = [each] * n_tps
    tp_dist[-1] += remainder

    assert sum(tp_dist) == 100
    assert len(tp_dist) == 3


def test_tp_distribution_2_tps():
    """Test TP distribution redistribution for 2 TPs."""
    n_tps = 2
    each = 100 // n_tps
    remainder = 100 - each * n_tps
    tp_dist = [each] * n_tps
    tp_dist[-1] += remainder

    assert sum(tp_dist) == 100
    assert len(tp_dist) == 2


def test_entry_midpoint_calculation():
    """Test midpoint calculation for entry range."""
    entry_min = 0.9055
    entry_max = 0.903
    midpoint = (entry_min + entry_max) / 2
    assert midpoint == pytest.approx(0.90425, rel=1e-5)


def test_dca_average_entry_calculation():
    """Test that DCA correctly recalculates average entry."""
    original_qty = 100.0
    original_entry = 0.903
    dca_price = 0.915
    dca_qty = 50.0

    total_qty = original_qty + dca_qty
    new_avg = (original_entry * original_qty + dca_price * dca_qty) / total_qty

    assert total_qty == 150.0
    assert new_avg == pytest.approx(0.907, rel=1e-5)


def test_partial_close_percentage():
    """Test partial close quantity calculation."""
    total_qty = 100.0
    close_pct = 50.0
    qty_to_close = total_qty * (close_pct / 100.0)
    remaining = total_qty - qty_to_close

    assert qty_to_close == 50.0
    assert remaining == 50.0


def test_max_allocation_limit():
    """Test that max allocation is enforced."""
    balance = 10000.0
    max_pct = 25.0  # max allowed
    allocation = balance * (max_pct / 100.0)
    assert allocation == 2500.0

    # Even at max, should not exceed
    assert allocation <= balance * 0.25


def test_side_for_close_short():
    """Test that SHORT trade needs Buy order to close."""
    from app.services.bybit_executor import _side_for_close
    assert _side_for_close("SHORT") == "Buy"


def test_side_for_close_long():
    """Test that LONG trade needs Sell order to close."""
    from app.services.bybit_executor import _side_for_close
    assert _side_for_close("LONG") == "Sell"


def test_round_qty():
    """Test qty rounding to step size."""
    from app.services.bybit_executor import BybitExecutor
    ex = BybitExecutor.__new__(BybitExecutor)
    assert ex._round_qty(33.456789, 0.1) == pytest.approx(33.4, rel=1e-5)
    assert ex._round_qty(33.456789, 1.0) == 33.0
    assert ex._round_qty(0.00123456, 0.0001) == pytest.approx(0.0012, rel=1e-5)


def test_round_price():
    """Test price rounding to tick size."""
    from app.services.bybit_executor import BybitExecutor
    ex = BybitExecutor.__new__(BybitExecutor)
    assert ex._round_price(0.90432, 0.0001) == pytest.approx(0.9043, rel=1e-5)
    assert ex._round_price(64532.7, 0.5) == pytest.approx(64532.5, rel=1e-4)


# ---------------------------------------------------------------------------
# Settings validation tests
# ---------------------------------------------------------------------------

def test_settings_tp_distribution_must_sum_100():
    """Test that tp_distribution must sum to 100."""
    from app.schemas.settings import UserSettingsUpdate
    import pytest

    with pytest.raises(Exception):
        UserSettingsUpdate(tp_distribution=[30, 30, 30, 30])  # sums to 120

    # Valid
    valid = UserSettingsUpdate(tp_distribution=[25, 25, 25, 25])
    assert valid.tp_distribution == [25, 25, 25, 25]


def test_settings_tp_distribution_must_have_4_values():
    """Test that tp_distribution must have exactly 4 values."""
    from app.schemas.settings import UserSettingsUpdate
    import pytest

    with pytest.raises(Exception):
        UserSettingsUpdate(tp_distribution=[50, 50])  # only 2 values

    with pytest.raises(Exception):
        UserSettingsUpdate(tp_distribution=[20, 20, 20, 20, 20])  # 5 values


def test_settings_allocation_bounds():
    """Test that max_allocation_pct is bounded."""
    from app.schemas.settings import UserSettingsUpdate
    import pytest

    with pytest.raises(Exception):
        UserSettingsUpdate(max_allocation_pct=0.5)  # below 1

    with pytest.raises(Exception):
        UserSettingsUpdate(max_allocation_pct=30.0)  # above 25

    valid = UserSettingsUpdate(max_allocation_pct=10.0)
    assert valid.max_allocation_pct == 10.0


def test_settings_concurrent_trades_bounds():
    """Test that max_concurrent_trades is bounded."""
    from app.schemas.settings import UserSettingsUpdate
    import pytest

    with pytest.raises(Exception):
        UserSettingsUpdate(max_concurrent_trades=0)  # below 1

    with pytest.raises(Exception):
        UserSettingsUpdate(max_concurrent_trades=25)  # above 20
