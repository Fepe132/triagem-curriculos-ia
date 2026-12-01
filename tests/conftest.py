"""Cliente falso da Anthropic: os testes rodam sem internet e sem gastar créditos."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest


@dataclass
class Bloco:
    type: str
    name: str = ""
    input: dict = field(default_factory=dict)
    text: str = ""


@dataclass
class Resposta:
    content: list[Bloco]
    stop_reason: str = "tool_use"


def chamada(nome: str, dados: dict) -> Resposta:
    return Resposta([Bloco("tool_use", name=nome, input=dados)])


class FakeMessages:
    """`responder` recebe os kwargs de messages.create e devolve uma Resposta (ou levanta exceção)."""

    def __init__(self, responder: Callable[[dict], Any]):
        self.responder = responder
        self.chamadas: list[dict] = []
        self._lock = threading.Lock()

    def create(self, **kwargs):
        with self._lock:
            self.chamadas.append(kwargs)
        return self.responder(kwargs)


class FakeAnthropic:
    def __init__(self, responder: Callable[[dict], Any]):
        self.messages = FakeMessages(responder)


REQUISITOS_PADRAO = {
    "titulo_vaga": "Estágio em Agentes de IA",
    "requisitos": [
        {"descricao": "Cursando Computação ou área relacionada", "tipo": "obrigatorio", "peso": 2},
        {"descricao": "Conhecimento básico em Python", "tipo": "obrigatorio", "peso": 3},
        {"descricao": "Experiência com APIs REST", "tipo": "desejavel", "peso": 1},
    ],
}


@pytest.fixture
def requisitos_padrao() -> dict:
    return REQUISITOS_PADRAO
