"""
Test suite for the AI Parser.
Uses mock Anthropic responses to avoid real API calls.
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.signal import ParsedSignal


# ---------------------------------------------------------------------------
# Sample signal messages (30+ cases covering all intent types and edge cases)
# ---------------------------------------------------------------------------
SAMPLE_SIGNALS = [
    # --- NEW_TRADE: Standard SHORT ---
    {
        "raw": (
            "SHORT SUI 🔽\n"
            "Entrada: 0.903 - 0.9055\n"
            "SL: 0.9185\n"
            "Alavancagem: 30x\n"
            "TP1: 0.8895\n"
            "TP2: 0.8830\n"
            "TP3: 0.8755\n"
            "TP4: 0.8615\n"
            "Ordem ativa\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_direction": "SHORT",
        "expected_symbol": "SUIUSDT",
        "expected_leverage": 30,
        "expected_sl": 0.9185,
        "expected_entry_min": 0.903,
        "expected_entry_max": 0.9055,
        "expected_tp_count": 4,
        "expected_tag": "#mack",
    },
    # --- NEW_TRADE: Standard LONG ---
    {
        "raw": (
            "LONG BTC 🔼\n"
            "Entrada: 64500 - 64800\n"
            "SL: 63900\n"
            "Alavancagem: 10x\n"
            "TP1: 65200\n"
            "TP2: 65800\n"
            "TP3: 66500\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_direction": "LONG",
        "expected_symbol": "BTCUSDT",
        "expected_leverage": 10,
        "expected_sl": 63900,
        "expected_tp_count": 3,
    },
    # --- NEW_TRADE: Only 2 TPs ---
    {
        "raw": (
            "SHORT ETH\n"
            "Entrada: 2800 - 2820\n"
            "SL: 2870\n"
            "Alavancagem: 20x\n"
            "TP1: 2750\n"
            "TP2: 2700\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "ETHUSDT",
        "expected_tp_count": 2,
    },
    # --- NEW_TRADE: No leverage specified ---
    {
        "raw": (
            "LONG SOL\n"
            "Entrada: 150 - 152\n"
            "SL: 145\n"
            "TP1: 158\n"
            "TP2: 165\n"
            "TP3: 175\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "SOLUSDT",
        "expected_leverage": None,
        "expected_tp_count": 3,
    },
    # --- NEW_TRADE: LONG with 4 TPs ---
    {
        "raw": (
            "LONG AVAX 🔼\n"
            "Entrada: 35.00 - 35.50\n"
            "SL: 33.80\n"
            "Alavancagem: 15x\n"
            "TP1: 36.50\n"
            "TP2: 37.20\n"
            "TP3: 38.00\n"
            "TP4: 39.50\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "AVAXUSDT",
        "expected_direction": "LONG",
        "expected_tp_count": 4,
    },
    # --- UPDATE_SL: Move to entry (phrase 1) ---
    {
        "raw": "Mover SL do SUI para o ponto de entrada",
        "expected_intent": "UPDATE_SL",
        "expected_symbol": "SUIUSDT",
        "expected_new_sl_price": "entry",
    },
    # --- UPDATE_SL: Move to entry (phrase 2) ---
    {
        "raw": "Mover SL para entrada",
        "expected_intent": "UPDATE_SL",
        "expected_new_sl_price": "entry",
    },
    # --- UPDATE_SL: Specific price ---
    {
        "raw": "SL BTC para 63500",
        "expected_intent": "UPDATE_SL",
        "expected_symbol": "BTCUSDT",
    },
    # --- UPDATE_SL: Move SL closer ---
    {
        "raw": "Mover SL do ETH para 2780",
        "expected_intent": "UPDATE_SL",
        "expected_symbol": "ETHUSDT",
    },
    # --- DCA: Standard ---
    {
        "raw": "DCA SUI em 0.9150",
        "expected_intent": "DCA",
        "expected_symbol": "SUIUSDT",
        "expected_dca_price": 0.915,
    },
    # --- DCA: Instruction to add ---
    {
        "raw": "Fazer DCA no BTC em 63800",
        "expected_intent": "DCA",
        "expected_symbol": "BTCUSDT",
        "expected_dca_price": 63800,
    },
    # --- DCA: With "adicionar" ---
    {
        "raw": "Adicionar posicao ETH em 2780",
        "expected_intent": "DCA",
        "expected_symbol": "ETHUSDT",
    },
    # --- CLOSE_TRADE: Standard close ---
    {
        "raw": "Fechar posicao SUI. Mercado mudou.",
        "expected_intent": "CLOSE_TRADE",
        "expected_symbol": "SUIUSDT",
    },
    # --- CLOSE_TRADE: Encerrar ---
    {
        "raw": "Encerrar posicao BTC agora",
        "expected_intent": "CLOSE_TRADE",
        "expected_symbol": "BTCUSDT",
    },
    # --- CLOSE_TRADE: Short command ---
    {
        "raw": "Fechar ETH",
        "expected_intent": "CLOSE_TRADE",
        "expected_symbol": "ETHUSDT",
    },
    # --- PARTIAL_CLOSE: 50% ---
    {
        "raw": "Fechar 50% da posicao SUI",
        "expected_intent": "PARTIAL_CLOSE",
        "expected_symbol": "SUIUSDT",
        "expected_close_pct": 50,
    },
    # --- PARTIAL_CLOSE: 75% ---
    {
        "raw": "Realizar 75% do lucro no BTC",
        "expected_intent": "PARTIAL_CLOSE",
        "expected_symbol": "BTCUSDT",
        "expected_close_pct": 75,
    },
    # --- UPDATE_TP: Remove a TP ---
    {
        "raw": "Remover TP4 do SUI",
        "expected_intent": "UPDATE_TP",
        "expected_symbol": "SUIUSDT",
    },
    # --- UPDATE_TP: Adjust TP ---
    {
        "raw": "Ajustar TP3 do ETH para 2900",
        "expected_intent": "UPDATE_TP",
        "expected_symbol": "ETHUSDT",
    },
    # --- IRRELEVANT: Greeting ---
    {
        "raw": "Bom dia galera! Mercado interessante hoje",
        "expected_intent": "IRRELEVANT",
    },
    # --- IRRELEVANT: Weekday motivation ---
    {
        "raw": "Vamos com tudo essa semana! 💪",
        "expected_intent": "IRRELEVANT",
    },
    # --- IRRELEVANT: Market analysis ---
    {
        "raw": "BTC está mostrando suporte em 63k. Aguardando confirmação.",
        "expected_intent": "IRRELEVANT",
    },
    # --- IRRELEVANT: Meme/emoji only ---
    {
        "raw": "😂😂😂",
        "expected_intent": "IRRELEVANT",
    },
    # --- IRRELEVANT: Thank you message ---
    {
        "raw": "Obrigado a todos! Grande semana.",
        "expected_intent": "IRRELEVANT",
    },
    # --- Edge case: Message with typos ---
    {
        "raw": (
            "SHROT SUI\n"
            "Entradaa: 0.905\n"
            "SL: 0.920\n"
            "Alavancagem: 25x\n"
            "TP1: 0.880\n"
            "TP2: 0.860\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "SUIUSDT",
    },
    # --- Edge case: Mixed language ---
    {
        "raw": (
            "SHORT ETH 🔽\n"
            "Entry: 2800 - 2820\n"
            "SL: 2870\n"
            "Leverage: 15x\n"
            "TP1: 2750\n"
            "TP2: 2700\n"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "ETHUSDT",
    },
    # --- Edge case: Single entry price (not a range) ---
    {
        "raw": (
            "LONG DOGE\n"
            "Entrada: 0.1250\n"
            "SL: 0.1180\n"
            "Alavancagem: 20x\n"
            "TP1: 0.1320\n"
            "TP2: 0.1400\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "DOGEUSDT",
    },
    # --- Edge case: Looks like a trade but is analysis ---
    {
        "raw": (
            "SUI está em 0.90. Se cair para 0.88 pode ser boa oportunidade de compra."
        ),
        "expected_intent": "IRRELEVANT",
    },
    # --- Edge case: Close with reason ---
    {
        "raw": "Fechar todas as posicoes. Noticias ruins no mercado.",
        "expected_intent": "CLOSE_TRADE",
    },
    # --- Edge case: XRP trade ---
    {
        "raw": (
            "SHORT XRP 🔽\n"
            "Entrada: 0.520 - 0.525\n"
            "SL: 0.540\n"
            "Alavancagem: 25x\n"
            "TP1: 0.505\n"
            "TP2: 0.490\n"
            "TP3: 0.475\n"
            "#mack"
        ),
        "expected_intent": "NEW_TRADE",
        "expected_symbol": "XRPUSDT",
        "expected_direction": "SHORT",
    },
    # --- DCA: No price, just instruction ---
    {
        "raw": "DCA SUI agora",
        "expected_intent": "DCA",
        "expected_symbol": "SUIUSDT",
    },
]


def make_mock_response(intent: str, **kwargs) -> dict:
    """Build a mock AI response for testing."""
    return {
        "intent": intent,
        "confidence": kwargs.get("confidence", 0.95),
        "symbol": kwargs.get("symbol", None),
        "direction": kwargs.get("direction", None),
        "entry_min": kwargs.get("entry_min", None),
        "entry_max": kwargs.get("entry_max", None),
        "stop_loss": kwargs.get("stop_loss", None),
        "leverage": kwargs.get("leverage", None),
        "take_profits": kwargs.get("take_profits", None),
        "dca_price": kwargs.get("dca_price", None),
        "new_sl_price": kwargs.get("new_sl_price", None),
        "close_percentage": kwargs.get("close_percentage", None),
        "tag": kwargs.get("tag", None),
    }


@pytest.fixture
def mock_ai_parser():
    """Create an AIParser with mocked Anthropic client."""
    with patch("app.services.ai_parser.anthropic.Anthropic") as mock_anthropic:
        from app.services.ai_parser import AIParser
        parser = AIParser.__new__(AIParser)
        parser.client = mock_anthropic.return_value
        parser.model = "claude-haiku-4-5-20251001"
        parser.confidence_threshold = 0.7
        parser._flagged_signals = []
        yield parser


def build_mock_message(content: str):
    """Build mock Anthropic message response."""
    mock_content = MagicMock()
    mock_content.text = content
    mock_response = MagicMock()
    mock_response.content = [mock_content]
    return mock_response


@pytest.mark.asyncio
async def test_parse_new_trade_short(mock_ai_parser):
    """Test parsing a standard SHORT trade."""
    expected = make_mock_response(
        "NEW_TRADE",
        symbol="SUIUSDT",
        direction="SHORT",
        entry_min=0.903,
        entry_max=0.9055,
        stop_loss=0.9185,
        leverage=30,
        take_profits=[
            {"level": 1, "price": 0.8895},
            {"level": 2, "price": 0.8830},
            {"level": 3, "price": 0.8755},
            {"level": 4, "price": 0.8615},
        ],
        tag="#mack",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[0]["raw"])

    assert result.intent == "NEW_TRADE"
    assert result.symbol == "SUIUSDT"
    assert result.direction == "SHORT"
    assert result.leverage == 30
    assert result.stop_loss == 0.9185
    assert len(result.take_profits) == 4
    assert result.tag == "#mack"


@pytest.mark.asyncio
async def test_parse_new_trade_long(mock_ai_parser):
    """Test parsing a standard LONG trade."""
    expected = make_mock_response(
        "NEW_TRADE",
        symbol="BTCUSDT",
        direction="LONG",
        entry_min=64500,
        entry_max=64800,
        stop_loss=63900,
        leverage=10,
        take_profits=[
            {"level": 1, "price": 65200},
            {"level": 2, "price": 65800},
            {"level": 3, "price": 66500},
        ],
        tag="#mack",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[1]["raw"])

    assert result.intent == "NEW_TRADE"
    assert result.direction == "LONG"
    assert result.symbol == "BTCUSDT"
    assert result.leverage == 10
    assert len(result.take_profits) == 3


@pytest.mark.asyncio
async def test_parse_new_trade_two_tps(mock_ai_parser):
    """Test parsing a trade with only 2 TPs."""
    expected = make_mock_response(
        "NEW_TRADE",
        symbol="ETHUSDT",
        direction="SHORT",
        entry_min=2800,
        entry_max=2820,
        stop_loss=2870,
        leverage=20,
        take_profits=[
            {"level": 1, "price": 2750},
            {"level": 2, "price": 2700},
        ],
        tag="#mack",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[2]["raw"])

    assert result.intent == "NEW_TRADE"
    assert len(result.take_profits) == 2


@pytest.mark.asyncio
async def test_parse_new_trade_no_leverage(mock_ai_parser):
    """Test parsing a trade with no leverage specified."""
    expected = make_mock_response(
        "NEW_TRADE",
        symbol="SOLUSDT",
        direction="LONG",
        entry_min=150,
        entry_max=152,
        stop_loss=145,
        leverage=None,
        take_profits=[
            {"level": 1, "price": 158},
            {"level": 2, "price": 165},
            {"level": 3, "price": 175},
        ],
        tag="#mack",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[3]["raw"])

    assert result.intent == "NEW_TRADE"
    assert result.leverage is None


@pytest.mark.asyncio
async def test_parse_update_sl_to_entry(mock_ai_parser):
    """Test parsing SL update to entry point."""
    expected = make_mock_response(
        "UPDATE_SL",
        symbol="SUIUSDT",
        new_sl_price="entry",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[5]["raw"])

    assert result.intent == "UPDATE_SL"
    assert result.symbol == "SUIUSDT"
    assert result.new_sl_price == "entry"


@pytest.mark.asyncio
async def test_parse_update_sl_specific_price(mock_ai_parser):
    """Test parsing SL update with specific price."""
    expected = make_mock_response(
        "UPDATE_SL",
        symbol="BTCUSDT",
        new_sl_price=63500,
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[7]["raw"])

    assert result.intent == "UPDATE_SL"
    assert result.new_sl_price == 63500


@pytest.mark.asyncio
async def test_parse_dca(mock_ai_parser):
    """Test parsing DCA instruction."""
    expected = make_mock_response(
        "DCA",
        symbol="SUIUSDT",
        dca_price=0.915,
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[9]["raw"])

    assert result.intent == "DCA"
    assert result.symbol == "SUIUSDT"
    assert result.dca_price == 0.915


@pytest.mark.asyncio
async def test_parse_close_trade(mock_ai_parser):
    """Test parsing close trade instruction."""
    expected = make_mock_response(
        "CLOSE_TRADE",
        symbol="SUIUSDT",
        confidence=0.97,
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[12]["raw"])

    assert result.intent == "CLOSE_TRADE"
    assert result.symbol == "SUIUSDT"


@pytest.mark.asyncio
async def test_parse_partial_close_50(mock_ai_parser):
    """Test parsing 50% partial close."""
    expected = make_mock_response(
        "PARTIAL_CLOSE",
        symbol="SUIUSDT",
        close_percentage=50,
        confidence=0.96,
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[15]["raw"])

    assert result.intent == "PARTIAL_CLOSE"
    assert result.close_percentage == 50


@pytest.mark.asyncio
async def test_parse_partial_close_75(mock_ai_parser):
    """Test parsing 75% partial close."""
    expected = make_mock_response(
        "PARTIAL_CLOSE",
        symbol="BTCUSDT",
        close_percentage=75,
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[16]["raw"])

    assert result.intent == "PARTIAL_CLOSE"
    assert result.close_percentage == 75


@pytest.mark.asyncio
async def test_parse_irrelevant_greeting(mock_ai_parser):
    """Test that greetings are classified as IRRELEVANT."""
    expected = make_mock_response("IRRELEVANT", confidence=0.99)
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[19]["raw"])

    assert result.intent == "IRRELEVANT"


@pytest.mark.asyncio
async def test_parse_irrelevant_market_analysis(mock_ai_parser):
    """Test that market analysis is IRRELEVANT."""
    expected = make_mock_response("IRRELEVANT", confidence=0.95)
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[21]["raw"])

    assert result.intent == "IRRELEVANT"


@pytest.mark.asyncio
async def test_parse_low_confidence_flagged(mock_ai_parser):
    """Test that low confidence signals are flagged."""
    expected = make_mock_response("NEW_TRADE", confidence=0.55, symbol="SUIUSDT")
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse("Some ambiguous message")

    assert result.intent == "LOW_CONFIDENCE"


@pytest.mark.asyncio
async def test_parse_edited_message_prefix(mock_ai_parser):
    """Test that edited messages are prefixed correctly."""
    expected = make_mock_response(
        "UPDATE_SL",
        symbol="SUIUSDT",
        new_sl_price="entry",
    )

    calls = []

    def capture_call(**kwargs):
        calls.append(kwargs)
        return build_mock_message(json.dumps(expected))

    mock_ai_parser.client.messages.create.side_effect = capture_call

    await mock_ai_parser.parse("Mover SL para entrada", is_edit=True)

    assert len(calls) == 1
    user_content = calls[0]["messages"][0]["content"]
    assert "[EDITED MESSAGE]" in user_content


@pytest.mark.asyncio
async def test_parse_json_error_raises(mock_ai_parser):
    """Test that invalid JSON from AI raises an error."""
    mock_ai_parser.client.messages.create.return_value = build_mock_message(
        "This is not JSON"
    )

    with pytest.raises(Exception):
        await mock_ai_parser.parse("Some message")


@pytest.mark.asyncio
async def test_parse_xrp_trade(mock_ai_parser):
    """Test parsing an XRP SHORT trade."""
    expected = make_mock_response(
        "NEW_TRADE",
        symbol="XRPUSDT",
        direction="SHORT",
        entry_min=0.520,
        entry_max=0.525,
        stop_loss=0.540,
        leverage=25,
        take_profits=[
            {"level": 1, "price": 0.505},
            {"level": 2, "price": 0.490},
            {"level": 3, "price": 0.475},
        ],
        tag="#mack",
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[29]["raw"])

    assert result.intent == "NEW_TRADE"
    assert result.symbol == "XRPUSDT"
    assert result.direction == "SHORT"


@pytest.mark.asyncio
async def test_parse_update_tp(mock_ai_parser):
    """Test parsing TP update instruction."""
    expected = make_mock_response(
        "UPDATE_TP",
        symbol="SUIUSDT",
        take_profits=[{"level": 4, "price": None}],
    )
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    result = await mock_ai_parser.parse(SAMPLE_SIGNALS[17]["raw"])

    assert result.intent == "UPDATE_TP"
    assert result.symbol == "SUIUSDT"


@pytest.mark.asyncio
async def test_parse_raw_message_preserved(mock_ai_parser):
    """Test that raw_message is always preserved in result."""
    expected = make_mock_response("IRRELEVANT")
    mock_ai_parser.client.messages.create.return_value = build_mock_message(json.dumps(expected))

    raw = "Bom dia!"
    result = await mock_ai_parser.parse(raw)

    assert result.raw_message == raw


# ---------------------------------------------------------------------------
# ParsedSignal schema tests
# ---------------------------------------------------------------------------
def test_parsed_signal_valid():
    """Test creating a valid ParsedSignal."""
    signal = ParsedSignal(
        intent="NEW_TRADE",
        confidence=0.95,
        symbol="SUIUSDT",
        direction="SHORT",
        entry_min=0.903,
        entry_max=0.9055,
        stop_loss=0.9185,
        leverage=30,
        take_profits=[{"level": 1, "price": 0.88}],
        tag="#mack",
        raw_message="SHORT SUI...",
    )
    assert signal.symbol == "SUIUSDT"
    assert signal.direction == "SHORT"


def test_parsed_signal_new_sl_as_string():
    """Test that new_sl_price can be the string 'entry'."""
    signal = ParsedSignal(
        intent="UPDATE_SL",
        confidence=0.95,
        symbol="SUIUSDT",
        new_sl_price="entry",
        raw_message="Mover SL para entrada",
    )
    assert signal.new_sl_price == "entry"


def test_parsed_signal_irrelevant_has_nulls():
    """Test that IRRELEVANT signals have null fields."""
    signal = ParsedSignal(
        intent="IRRELEVANT",
        confidence=0.99,
        raw_message="Bom dia!",
    )
    assert signal.symbol is None
    assert signal.direction is None
    assert signal.stop_loss is None
