import pytest

from triagem.anonimizacao import anonimizar
from triagem.extracao import ErroExtracao, extrair_texto, listar_curriculos

TEXTO_LONGO = "Experiência com Python e FastAPI em projetos acadêmicos. " * 6


def test_extrai_txt_e_limpa_espacos(tmp_path):
    arq = tmp_path / "cv.txt"
    arq.write_text("Linha   com    espaços\n\n\n\n" + TEXTO_LONGO, encoding="utf-8")
    texto = extrair_texto(arq)
    assert "Linha com espaços" in texto and "\n\n\n" not in texto


def test_extrai_docx_incluindo_tabelas(tmp_path):
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph(TEXTO_LONGO)
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Linguagens", "Python, SQL"
    d.save(tmp_path / "cv.docx")
    assert "Linguagens | Python, SQL" in extrair_texto(tmp_path / "cv.docx")


def test_formato_nao_suportado_e_texto_curto(tmp_path):
    (tmp_path / "foto.png").write_bytes(b"x")
    with pytest.raises(ErroExtracao, match="não suportado"):
        extrair_texto(tmp_path / "foto.png")
    (tmp_path / "curto.txt").write_text("só isso")
    with pytest.raises(ErroExtracao, match="OCR"):
        extrair_texto(tmp_path / "curto.txt")


def test_listar_curriculos_ignora_outros_arquivos(tmp_path):
    for nome in ["b.pdf", "a.md", "c.docx", "nota.xlsx", "foto.jpg"]:
        (tmp_path / nome).write_text("x")
    assert [p.name for p in listar_curriculos(tmp_path)] == ["a.md", "b.pdf", "c.docx"]
    with pytest.raises(ErroExtracao):
        listar_curriculos(tmp_path / "nao-existe")


def test_anonimiza_dados_pessoais():
    texto = (
        "Maria da Silva Santos\n"
        "maria.santos@gmail.com | (87) 99812-3456 | +55 81 98877-6655 | CPF 123.456.789-09\n"
        "linkedin.com/in/maria | CEP 56300-000 | 24 anos | casada | Nascida em 10/02/2002\n"
        "Formação: Ciência da Computação. 2 anos de experiência com Python."
    )
    anon = anonimizar(texto)
    for dado in ["Maria", "gmail", "99812", "98877", "123.456", "linkedin", "56300", "24 anos", "casada", "2002"]:
        assert dado not in anon.texto, dado
    assert "2 anos de experiência com Python" in anon.texto  # experiência não é idade
    assert anon.removidos["TELEFONE"] == 2
    assert anon.texto.startswith("[NOME]") and anon.removidos["NOME"] == 1


def test_nao_confunde_titulo_com_nome():
    anon = anonimizar("CURRÍCULO\nFormação Acadêmica\nPython, SQL")
    assert "NOME" not in anon.removidos and anon.total_removido == 0


def test_nome_removido_em_todo_o_texto():
    anon = anonimizar("Carla Mendes Rocha\nPython\nCarla liderou o projeto. Assinado: Carla Mendes Rocha")
    assert "Carla" not in anon.texto and anon.texto.count("[NOME]") == 3
