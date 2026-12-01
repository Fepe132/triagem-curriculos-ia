import pytest

from triagem.modelos import AvaliacaoRequisito, Requisito
from triagem.pontuacao import calcular_nota, evidencia_existe, verificar_evidencias

CV = "Bacharelado em Ciência da Computação (6º período). Habilidades: Python (pandas, FastAPI), SQL e Git."

REQS = [
    Requisito("R1", "Cursando Computação", "obrigatorio", 2),
    Requisito("R2", "Python", "obrigatorio", 3),
    Requisito("R3", "APIs REST", "desejavel", 1),
]


def av(rid, veredito, evidencia="", ok=True):
    return AvaliacaoRequisito(rid, veredito, evidencia, "", ok)


@pytest.mark.parametrize(
    "trecho",
    [
        "Python (pandas, FastAPI)",
        "python pandas fastapi",  # sem pontuação / caixa
        "Ciencia da Computacao",  # sem acento
        "Habilidades: Python (pandas, FastAPI), SQL e Git e Docker",  # cauda inventada, 80% bate
    ],
)
def test_evidencia_encontrada(trecho):
    assert evidencia_existe(trecho, CV)


@pytest.mark.parametrize("trecho", ["", "Experiência com Kubernetes", "Java"])
def test_evidencia_inexistente(trecho):
    assert not evidencia_existe(trecho, CV)


def test_verificar_evidencias_rebaixa_alucinacao():
    avs = [
        av("R1", "atende", "Ciência da Computação"),
        av("R3", "atende", "3 anos com APIs REST em produção"),
        av("R2", "nao_atende"),
    ]
    alertas = verificar_evidencias(avs, CV)
    assert avs[0].veredito == "atende" and avs[0].evidencia_verificada
    assert avs[1].veredito == "nao_atende" and not avs[1].evidencia_verificada
    assert len(alertas) == 1 and "R3" in alertas[0]


def test_nota_maxima_e_minima():
    assert calcular_nota(REQS, [av("R1", "atende"), av("R2", "atende"), av("R3", "atende")]) == (100.0, True)
    assert calcular_nota(REQS, [av("R1", "nao_atende"), av("R2", "nao_atende"), av("R3", "nao_atende")]) == (0.0, False)


def test_pesos_obrigatorio_valem_o_dobro():
    # pesos efetivos: R1 = 2*2 = 4, R2 = 3*2 = 6, R3 = 1*1 = 1 -> total 11
    nota, ok = calcular_nota(REQS, [av("R1", "atende"), av("R2", "parcial"), av("R3", "nao_atende")])
    assert nota == round(100 * (4 + 3) / 11, 1) and ok  # parcial não elimina


def test_obrigatorio_nao_atendido_e_requisito_faltando():
    nota, ok = calcular_nota(REQS, [av("R2", "atende"), av("R3", "atende")])  # R1 não avaliado
    assert not ok and nota == round(100 * 7 / 11, 1)
