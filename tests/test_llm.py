import pytest

from tests.conftest import Bloco, FakeAnthropic, Resposta, chamada
from triagem.llm import ErroLLM, chamar_ferramenta

FERRAMENTA = {"name": "registrar", "description": "x", "input_schema": {"type": "object", "properties": {}}}


class ErroAPI(Exception):
    def __init__(self, status_code):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


def test_forca_a_ferramenta_e_devolve_o_input():
    fake = FakeAnthropic(lambda kw: chamada("registrar", {"ok": True}))
    assert chamar_ferramenta(fake, "sys", "msg", FERRAMENTA) == {"ok": True}
    kw = fake.messages.chamadas[0]
    assert kw["tool_choice"] == {"type": "tool", "name": "registrar"}
    assert kw["tools"] == [FERRAMENTA] and kw["system"] == "sys"


def test_tenta_de_novo_em_erro_transitorio():
    respostas = [ErroAPI(529), ErroAPI(429), chamada("registrar", {"ok": 1})]

    def responder(_):
        r = respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    fake = FakeAnthropic(responder)
    assert chamar_ferramenta(fake, "s", "m", FERRAMENTA, tentativas=3, espera_base=0) == {"ok": 1}
    assert len(fake.messages.chamadas) == 3


def test_erro_permanente_nao_tenta_de_novo():
    def responder(_):
        raise ErroAPI(400)

    fake = FakeAnthropic(responder)
    with pytest.raises(ErroLLM, match="400"):
        chamar_ferramenta(fake, "s", "m", FERRAMENTA, tentativas=3, espera_base=0)
    assert len(fake.messages.chamadas) == 1


def test_desiste_depois_das_tentativas():
    def responder(_):
        raise ErroAPI(503)

    with pytest.raises(ErroLLM):
        chamar_ferramenta(FakeAnthropic(responder), "s", "m", FERRAMENTA, tentativas=2, espera_base=0)


def test_respostas_invalidas():
    sem_ferramenta = FakeAnthropic(lambda kw: Resposta([Bloco("text", text="oi")], "end_turn"))
    with pytest.raises(ErroLLM, match="não retornou"):
        chamar_ferramenta(sem_ferramenta, "s", "m", FERRAMENTA)
    cortada = FakeAnthropic(lambda kw: Resposta([], "max_tokens"))
    with pytest.raises(ErroLLM, match="limite de tokens"):
        chamar_ferramenta(cortada, "s", "m", FERRAMENTA)
