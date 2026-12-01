"""Cálculo da nota e verificação das evidências — tudo determinístico, em Python.

O modelo só dá o veredito por requisito (atende / parcial / não atende) e a evidência.
A nota final é calculada aqui, com regras fixas. Assim:
  - a mesma avaliação sempre gera a mesma nota (reprodutível);
  - os pesos são transparentes e fáceis de ajustar;
  - o modelo não "inventa" um número como 87,5 sem explicação.
"""

import re
import unicodedata

from triagem.modelos import AvaliacaoRequisito, Requisito

VALOR_VEREDITO = {"atende": 1.0, "parcial": 0.5, "nao_atende": 0.0}
MULTIPLICADOR_TIPO = {"obrigatorio": 2.0, "desejavel": 1.0}  # obrigatórios valem o dobro


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos, sem pontuação e com espaços únicos — para comparar trechos."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^\w\s]", " ", texto.lower())
    return re.sub(r"\s+", " ", texto).strip()


def evidencia_existe(evidencia: str, curriculo: str) -> bool:
    """A evidência citada pelo modelo aparece mesmo no currículo? (proteção contra alucinação)"""
    ev = normalizar(evidencia)
    if not ev:
        return False
    cv = normalizar(curriculo)
    if ev in cv:
        return True
    # tolera cortes nas pontas: aceita se ~80% das palavras aparecem em sequência
    palavras = ev.split()
    if len(palavras) < 4:
        return False
    janela = max(3, int(len(palavras) * 0.8))
    return any(" ".join(palavras[i : i + janela]) in cv for i in range(len(palavras) - janela + 1))


def verificar_evidencias(avaliacoes: list[AvaliacaoRequisito], curriculo: str) -> list[str]:
    """Rebaixa para 'nao_atende' todo veredito positivo cuja evidência não está no currículo."""
    alertas = []
    for av in avaliacoes:
        if av.veredito == "nao_atende":
            continue
        if not evidencia_existe(av.evidencia, curriculo):
            av.evidencia_verificada = False
            alertas.append(
                f"Requisito {av.requisito_id}: evidência citada não foi encontrada no currículo; "
                f"veredito '{av.veredito}' rebaixado para 'nao_atende'."
            )
            av.veredito = "nao_atende"
    return alertas


def calcular_nota(requisitos: list[Requisito], avaliacoes: list[AvaliacaoRequisito]) -> tuple[float, bool]:
    """Retorna (nota de 0 a 100, atende_todos_os_obrigatorios)."""
    por_id = {a.requisito_id: a for a in avaliacoes}
    total = obtido = 0.0
    atende_obrigatorios = True

    for req in requisitos:
        peso = req.peso * MULTIPLICADOR_TIPO[req.tipo]
        total += peso
        av = por_id.get(req.id)
        valor = VALOR_VEREDITO[av.veredito] if av else 0.0  # requisito não avaliado conta como 0
        obtido += peso * valor
        if req.tipo == "obrigatorio" and valor == 0.0:
            atende_obrigatorios = False

    nota = round(100 * obtido / total, 1) if total else 0.0
    return nota, atende_obrigatorios
