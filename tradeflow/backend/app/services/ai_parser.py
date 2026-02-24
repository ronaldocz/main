import json
import logging
from typing import Optional

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.schemas.signal import ParsedSignal

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are a crypto trading signal parser. You receive messages from a
Portuguese-language Telegram trading channel and must classify and
extract structured data.

## CLASSIFICATION RULES:
1. If the message contains entry prices (Entrada), SL, and TP levels,
   classify as NEW_TRADE
2. If the message mentions moving SL or updating stop loss,
   classify as UPDATE_SL
3. If the message mentions adjusting or removing TP levels,
   classify as UPDATE_TP
4. If the message mentions DCA or adding to a position,
   classify as DCA
5. If the message mentions closing/encerrar a position,
   classify as CLOSE_TRADE
6. If the message mentions closing a percentage,
   classify as PARTIAL_CLOSE
7. Everything else (greetings, commentary, analysis,
   general discussion) is IRRELEVANT

## SYMBOL MAPPING:
- Always append 'USDT' to the coin name (SUI -> SUIUSDT, BTC -> BTCUSDT)
- Common abbreviations: ETH, BTC, SOL, SUI, DOGE, XRP, ADA, AVAX, LINK

## DIRECTION DETECTION:
- SHORT indicators: "SHORT", arrow down emoji (🔽), "venda"
- LONG indicators: "LONG", arrow up emoji (🔼), "compra"

## EXTRACTION RULES:
- Entry range: look for "Entrada:" with one or two prices separated by " - "
- Stop loss: look for "SL:" followed by a price
- Leverage: look for "Alavancagem:" or just a number followed by "x"
- Take profits: look for "TP1:", "TP2:", etc. followed by prices
- Tags: look for hashtags like "#mack"
- DCA price: look for price after "DCA" keyword
- "Mover SL para entrada" means set SL to the entry price
- "Mover SL para o ponto de entrada" means set SL to entry price

## OUTPUT FORMAT:
Respond ONLY with valid JSON matching this schema. No markdown,
no explanation, no backticks.

{
  "intent": "NEW_TRADE|UPDATE_SL|UPDATE_TP|DCA|CLOSE_TRADE|PARTIAL_CLOSE|IRRELEVANT",
  "confidence": 0.0-1.0,
  "symbol": "SUIUSDT" or null,
  "direction": "LONG" or "SHORT" or null,
  "entry_min": number or null,
  "entry_max": number or null,
  "stop_loss": number or null,
  "leverage": number or null,
  "take_profits": [{"level": 1, "price": 0.88}] or null,
  "dca_price": number or null,
  "new_sl_price": number or "entry" or null,
  "close_percentage": number or null,
  "tag": "#mack" or null
}

## FEW-SHOT EXAMPLES:

--- Input: "SHORT SUI 🔽\\nEntrada: 0.903 - 0.9055\\nSL: 0.9185\\nAlavancagem: 30x\\nTP1: 0.8895\\nTP2: 0.8830\\nTP3: 0.8755\\nTP4: 0.8615\\nOrdem ativa\\n#mack"
--- Output:
{"intent":"NEW_TRADE","confidence":0.99,"symbol":"SUIUSDT","direction":"SHORT","entry_min":0.903,"entry_max":0.9055,"stop_loss":0.9185,"leverage":30,"take_profits":[{"level":1,"price":0.8895},{"level":2,"price":0.883},{"level":3,"price":0.8755},{"level":4,"price":0.8615}],"dca_price":null,"new_sl_price":null,"close_percentage":null,"tag":"#mack"}

--- Input: "Mover SL do SUI para o ponto de entrada"
--- Output:
{"intent":"UPDATE_SL","confidence":0.95,"symbol":"SUIUSDT","direction":null,"entry_min":null,"entry_max":null,"stop_loss":null,"leverage":null,"take_profits":null,"dca_price":null,"new_sl_price":"entry","close_percentage":null,"tag":null}

--- Input: "Bom dia galera! Mercado interessante hoje"
--- Output:
{"intent":"IRRELEVANT","confidence":0.99,"symbol":null,"direction":null,"entry_min":null,"entry_max":null,"stop_loss":null,"leverage":null,"take_profits":null,"dca_price":null,"new_sl_price":null,"close_percentage":null,"tag":null}

--- Input: "DCA SUI em 0.9150"
--- Output:
{"intent":"DCA","confidence":0.95,"symbol":"SUIUSDT","direction":null,"entry_min":null,"entry_max":null,"stop_loss":null,"leverage":null,"take_profits":null,"dca_price":0.915,"new_sl_price":null,"close_percentage":null,"tag":null}

--- Input: "LONG BTC 🔼\\nEntrada: 64500 - 64800\\nSL: 63900\\nAlavancagem: 10x\\nTP1: 65200\\nTP2: 65800\\nTP3: 66500\\n#mack"
--- Output:
{"intent":"NEW_TRADE","confidence":0.99,"symbol":"BTCUSDT","direction":"LONG","entry_min":64500,"entry_max":64800,"stop_loss":63900,"leverage":10,"take_profits":[{"level":1,"price":65200},{"level":2,"price":65800},{"level":3,"price":66500}],"dca_price":null,"new_sl_price":null,"close_percentage":null,"tag":"#mack"}

--- Input: "Fechar posicao SUI. Mercado mudou."
--- Output:
{"intent":"CLOSE_TRADE","confidence":0.97,"symbol":"SUIUSDT","direction":null,"entry_min":null,"entry_max":null,"stop_loss":null,"leverage":null,"take_profits":null,"dca_price":null,"new_sl_price":null,"close_percentage":null,"tag":null}

--- Input: "Fechar 50% da posicao SUI"
--- Output:
{"intent":"PARTIAL_CLOSE","confidence":0.96,"symbol":"SUIUSDT","direction":null,"entry_min":null,"entry_max":null,"stop_loss":null,"leverage":null,"take_profits":null,"dca_price":null,"new_sl_price":null,"close_percentage":50,"tag":null}
"""


class AIParser:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.AI_MODEL
        self.confidence_threshold = settings.AI_CONFIDENCE_THRESHOLD
        self._flagged_signals: list = []

    @retry(
        stop=stop_after_attempt(settings.AI_MAX_RETRIES + 1),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def parse(self, raw_text: str, is_edit: bool = False) -> Optional[ParsedSignal]:
        user_msg = raw_text
        if is_edit:
            user_msg = f"[EDITED MESSAGE] {raw_text}"

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=500,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            )

            raw_json = response.content[0].text.strip()
            data = json.loads(raw_json)
            data["raw_message"] = raw_text

            parsed = ParsedSignal(**data)

            if parsed.confidence < self.confidence_threshold:
                logger.warning(
                    "Low confidence signal: %.2f for intent=%s",
                    parsed.confidence,
                    parsed.intent,
                )
                parsed.intent = "LOW_CONFIDENCE"
                self._flagged_signals.append(parsed)

            logger.info(
                "Parsed signal: intent=%s symbol=%s confidence=%.2f",
                parsed.intent,
                parsed.symbol,
                parsed.confidence,
            )
            return parsed

        except json.JSONDecodeError as e:
            logger.error("Failed to parse AI response as JSON: %s", e)
            raise
        except Exception as e:
            logger.error("AI parser error: %s", e)
            raise

    async def flag_for_review(self, parsed: ParsedSignal) -> None:
        self._flagged_signals.append(parsed)
        logger.warning("Signal flagged for manual review: %s", parsed.raw_message[:100])
