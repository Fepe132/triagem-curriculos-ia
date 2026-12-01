"""Chamada ao Claude com saída estruturada.

Usamos tool use com `tool_choice` forçado: o modelo é obrigado a "chamar" a ferramenta,
e o argumento dessa chamada é um JSON que segue o `input_schema`. É a forma mais confiável
de obter JSON válido sem depender de o modelo formatar texto corretamente.
"""

import logging
import time
from typing import Any

from triagem.config import settings

log = logging.getLogger(__name__)


class ErroLLM(Exception):
    pass


def criar_cliente() -> Any:
    import anthropic  # import tardio: os testes usam um cliente falso

    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _erro_transitorio(e: Exception) -> bool:
    """Erros que valem nova tentativa: limite de taxa, sobrecarga, timeout, 5xx."""
    status = getattr(e, "status_code", None)
    if status in (408, 429, 500, 502, 503, 504, 529):
        return True
    return type(e).__name__ in {"APIConnectionError", "APITimeoutError", "RateLimitError", "InternalServerError"}


def chamar_ferramenta(
    cliente: Any,
    system: str,
    mensagem: str,
    ferramenta: dict[str, Any],
    tentativas: int | None = None,
    espera_base: float = 2.0,
) -> dict[str, Any]:
    """Força o modelo a responder chamando `ferramenta` e devolve o input dessa chamada."""
    tentativas = tentativas or settings.tentativas
    ultimo_erro: Exception | None = None

    for tentativa in range(1, tentativas + 1):
        try:
            resposta = cliente.messages.create(
                model=settings.modelo,
                max_tokens=settings.max_tokens,
                system=system,
                tools=[ferramenta],
                tool_choice={"type": "tool", "name": ferramenta["name"]},
                messages=[{"role": "user", "content": mensagem}],
            )
        except Exception as e:
            if not _erro_transitorio(e) or tentativa == tentativas:
                raise ErroLLM(f"Falha na API: {e}") from e
            ultimo_erro = e
            espera = espera_base * 2 ** (tentativa - 1)  # backoff exponencial: 2s, 4s, 8s...
            log.warning("Erro transitório (%s). Nova tentativa em %.0fs.", e, espera)
            time.sleep(espera)
            continue

        if getattr(resposta, "stop_reason", None) == "max_tokens":
            raise ErroLLM("Resposta cortada por limite de tokens. Aumente CLAUDE_MAX_TOKENS.")
        for bloco in resposta.content:
            if bloco.type == "tool_use" and bloco.name == ferramenta["name"]:
                return bloco.input
        raise ErroLLM("O modelo não retornou a chamada de ferramenta esperada.")

    raise ErroLLM(f"Falha após {tentativas} tentativas: {ultimo_erro}")
