"""Remove dados pessoais do currículo antes de enviar ao modelo.

Dois motivos:
  1. LGPD / minimização: o modelo não precisa de e-mail, telefone ou CPF para avaliar competências.
  2. Viés: nome, idade, foto, estado civil e endereço não devem influenciar a nota.

O nome é detectado de forma heurística (primeira linha "com cara de nome"). Não é perfeito,
por isso o relatório final usa o nome do arquivo e a decisão final é sempre de uma pessoa.
"""

import re
from dataclasses import dataclass, field

PADROES: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")),
    ("CPF", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")),
    ("TELEFONE", re.compile(r"(\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b")),
    ("CEP", re.compile(r"\b\d{5}-\d{3}\b")),
    ("LINK", re.compile(r"(https?://)?(www\.)?(linkedin\.com|github\.com|instagram\.com)/\S+", re.I)),
    ("DATA_NASCIMENTO", re.compile(r"(nascid[oa] em|data de nascimento:?)\s*\d{1,2}/\d{1,2}/\d{2,4}", re.I)),
    ("IDADE", re.compile(r"\b\d{2}\s+anos(\s+de\s+idade)?\b(?!\s+de\s+experi)", re.I)),
    ("ESTADO_CIVIL", re.compile(r"\b(solteir[oa]|casad[oa]|divorciad[oa]|viúv[oa])\b", re.I)),
]

_NOME = re.compile(r"^[A-ZÀ-Ý][a-zà-ÿ]+(\s+(d[aeo]s?|[A-ZÀ-Ý][a-zà-ÿ]+)){1,5}$")
# Títulos comuns de seção que têm "formato de nome" (duas palavras capitalizadas)
_NAO_E_NOME = {
    "curriculo",
    "currículo",
    "formação",
    "formacao",
    "acadêmica",
    "academica",
    "experiência",
    "experiencia",
    "profissional",
    "habilidades",
    "competências",
    "competencias",
    "objetivo",
    "resumo",
    "perfil",
    "dados",
    "pessoais",
    "contato",
    "projetos",
    "idiomas",
    "cursos",
    "certificações",
    "vitae",
}


def _parece_nome(linha: str) -> bool:
    linha = linha.strip()
    return bool(_NOME.match(linha)) and not any(p.lower() in _NAO_E_NOME for p in linha.split())


@dataclass
class TextoAnonimizado:
    texto: str
    removidos: dict[str, int] = field(default_factory=dict)  # tipo -> quantidade

    @property
    def total_removido(self) -> int:
        return sum(self.removidos.values())


def anonimizar(texto: str) -> TextoAnonimizado:
    removidos: dict[str, int] = {}

    for linha in texto.splitlines()[:3]:  # o nome costuma estar no topo
        if _parece_nome(linha):
            nome = linha.strip()
            # troca o nome em todo o texto (assinaturas, "Sobre a Maria..." etc.)
            texto, n = re.subn(re.escape(nome), "[NOME]", texto)
            primeiro = nome.split()[0]
            texto, n2 = re.subn(rf"\b{re.escape(primeiro)}\b", "[NOME]", texto)
            removidos["NOME"] = n + n2
            break

    for tipo, padrao in PADROES:
        texto, n = padrao.subn(f"[{tipo}]", texto)
        if n:
            removidos[tipo] = removidos.get(tipo, 0) + n

    return TextoAnonimizado(texto=texto, removidos=removidos)
