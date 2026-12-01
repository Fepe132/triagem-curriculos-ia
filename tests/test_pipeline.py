import csv
import json

from tests.conftest import REQUISITOS_PADRAO, FakeAnthropic, chamada
from triagem.__main__ import main
from triagem.pipeline import executar_triagem
from triagem.relatorio import gerar_html, salvar_relatorios

VAGA = "Estágio em Agentes de IA. Requisitos: cursando Computação, Python. Diferencial: APIs REST. " * 3

CVS = {
    "forte.md": "Joana Pereira Lima\njoana@email.com\nCursando Ciência da Computação. Python e FastAPI. "
    "Criei uma API REST com FastAPI para um projeto. " * 2,
    "medio.txt": "Pedro Rocha Alves\nCursando Sistemas de Informação. Sei um pouco de Python básico. " * 3,
    "fraco.txt": "Lucas Matos Silva\nCursando Administração. Excel avançado e atendimento ao cliente. " * 3,
    "mentiroso.txt": "Rafael Dias Costa\nCursando Ciência da Computação. Gosto de tecnologia. " * 3,
}

# Avaliação "devolvida pelo modelo" para cada currículo, identificada por uma palavra do texto
AVALIACOES = {
    "FastAPI": [
        ("R1", "atende", "Cursando Ciência da Computação"),
        ("R2", "atende", "Python e FastAPI"),
        ("R3", "atende", "Criei uma API REST com FastAPI"),
    ],
    "Python básico": [
        ("R1", "atende", "Cursando Sistemas de Informação"),
        ("R2", "parcial", "Python básico"),
        ("R3", "nao_atende", ""),
    ],
    "Administração": [("R1", "nao_atende", ""), ("R2", "nao_atende", ""), ("R3", "nao_atende", "")],
    # alucinação: cita Python e API que não existem no currículo; e esquece de avaliar o R3
    "Gosto de tecnologia": [
        ("R1", "atende", "Cursando Ciência da Computação"),
        ("R2", "atende", "Domina Python há 3 anos com Django"),
    ],
}


def responder(kwargs):
    nome = kwargs["tool_choice"]["name"]
    if nome == "registrar_requisitos":
        return chamada(nome, REQUISITOS_PADRAO)
    msg = kwargs["messages"][0]["content"]
    chave = next(k for k in AVALIACOES if k in msg)
    return chamada(
        nome,
        {
            "avaliacoes": [
                {"requisito_id": r, "veredito": v, "evidencia": e, "justificativa": "ok"}
                for r, v, e in AVALIACOES[chave]
            ]
            + [{"requisito_id": "R99", "veredito": "atende", "evidencia": "", "justificativa": "id inventado"}],
            "resumo": f"Resumo {chave} <script>",
            "pontos_fortes": ["a"],
            "lacunas": ["b"],
            "perguntas_entrevista": ["c?"],
            "alertas": [],
        },
    )


def preparar(tmp_path):
    (tmp_path / "vaga.md").write_text(VAGA, encoding="utf-8")
    pasta = tmp_path / "cvs"
    pasta.mkdir()
    for nome, texto in CVS.items():
        (pasta / nome).write_text(texto, encoding="utf-8")
    (pasta / "vazio.txt").write_text("curto demais")
    return tmp_path / "vaga.md", pasta


def test_triagem_completa(tmp_path):
    vaga, pasta = preparar(tmp_path)
    fake = FakeAnthropic(responder)
    res = executar_triagem(fake, vaga, pasta, workers=3)

    ordem = [c.arquivo for c in res.candidatos]
    assert ordem == ["forte.md", "medio.txt", "mentiroso.txt", "fraco.txt", "vazio.txt"]

    forte, medio, mentiroso, fraco, vazio = res.candidatos
    assert forte.nota == 100.0 and forte.atende_obrigatorios
    assert medio.atende_obrigatorios and 0 < medio.nota < 100
    assert not fraco.atende_obrigatorios and fraco.nota == 0
    assert vazio.erro and "OCR" in vazio.erro  # erro isolado, não derruba a triagem

    # proteção contra alucinação: R2 rebaixado, R3 ausente conta zero, id inventado descartado
    assert not mentiroso.atende_obrigatorios
    assert any("R2" in a and "rebaixado" in a for a in mentiroso.alertas)
    assert any("R3" in a for a in mentiroso.alertas)
    assert all(a.requisito_id != "R99" for c in res.candidatos for a in c.avaliacoes)

    # dados pessoais não chegam ao modelo
    enviados = " ".join(k["messages"][0]["content"] for k in fake.messages.chamadas)
    assert "joana@email.com" not in enviados and "Joana" not in enviados and "[NOME]" in enviados
    assert len(fake.messages.chamadas) == 1 + 4  # 1 vaga + 4 currículos válidos


def test_relatorios(tmp_path):
    vaga, pasta = preparar(tmp_path)
    res = executar_triagem(FakeAnthropic(responder), vaga, pasta, workers=2)
    caminhos = salvar_relatorios(res, tmp_path / "saida")

    html = caminhos["html"].read_text(encoding="utf-8")
    assert "<script>" not in gerar_html(res) and "&lt;script&gt;" in html  # conteúdo escapado
    assert "decisão é sempre de uma pessoa" in html

    with caminhos["csv"].open(encoding="utf-8-sig") as f:
        linhas = list(csv.reader(f, delimiter=";"))
    assert linhas[0][:4] == ["posicao", "arquivo", "nota", "atende_obrigatorios"]
    assert linhas[1][1:4] == ["forte.md", "100,0", "sim"]

    dados = json.loads(caminhos["json"].read_text(encoding="utf-8"))
    assert len(dados["requisitos"]) == 3 and len(dados["candidatos"]) == 5


def test_cli_exige_chave(monkeypatch, capsys):
    monkeypatch.setattr("triagem.__main__.settings", type("S", (), {"anthropic_api_key": ""})())
    assert main(["--vaga", "x", "--curriculos", "y"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
