"""Leitura do texto de currículos e vagas em .txt, .md, .pdf e .docx."""

import re
from pathlib import Path

FORMATOS_SUPORTADOS = {".txt", ".md", ".pdf", ".docx"}
MIN_CARACTERES = 200  # abaixo disso o PDF provavelmente é uma imagem escaneada


class ErroExtracao(Exception):
    pass


def _limpar(texto: str) -> str:
    texto = texto.replace("\x00", "")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def _ler_pdf(caminho: Path) -> str:
    from pypdf import PdfReader

    leitor = PdfReader(str(caminho))
    return "\n".join(pagina.extract_text() or "" for pagina in leitor.pages)


def _ler_docx(caminho: Path) -> str:
    import docx

    documento = docx.Document(str(caminho))
    partes = [p.text for p in documento.paragraphs]
    for tabela in documento.tables:  # muitos currículos usam tabelas para layout
        for linha in tabela.rows:
            partes.append(" | ".join(c.text for c in linha.cells))
    return "\n".join(partes)


def extrair_texto(caminho: str | Path) -> str:
    caminho = Path(caminho)
    sufixo = caminho.suffix.lower()
    if sufixo not in FORMATOS_SUPORTADOS:
        raise ErroExtracao(f"Formato não suportado: {sufixo} ({caminho.name})")

    try:
        if sufixo == ".pdf":
            texto = _ler_pdf(caminho)
        elif sufixo == ".docx":
            texto = _ler_docx(caminho)
        else:
            texto = caminho.read_text(encoding="utf-8", errors="replace")
    except ErroExtracao:
        raise
    except Exception as e:
        raise ErroExtracao(f"Não foi possível ler {caminho.name}: {e}") from e

    texto = _limpar(texto)
    if len(texto) < MIN_CARACTERES:
        raise ErroExtracao(
            f"{caminho.name} tem pouco texto ({len(texto)} caracteres). "
            "Se for um PDF escaneado, é preciso aplicar OCR antes."
        )
    return texto


def listar_curriculos(pasta: str | Path) -> list[Path]:
    pasta = Path(pasta)
    if not pasta.is_dir():
        raise ErroExtracao(f"Pasta não encontrada: {pasta}")
    return sorted(p for p in pasta.iterdir() if p.suffix.lower() in FORMATOS_SUPORTADOS)
