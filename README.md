# 📄 Triagem de Currículos com IA

Agente que lê uma **descrição de vaga** e uma pasta de **currículos** (PDF, DOCX, TXT ou MD) e gera um **ranking explicável**: para cada requisito da vaga, diz se o candidato atende, **com o trecho do currículo que comprova**.

Feito com **Python** e **Claude (Anthropic)** usando saída estruturada via tool use.

![CI](https://github.com/Fepe132/triagem-curriculos-ia/actions/workflows/ci.yml/badge.svg)

> ⚠️ Ferramenta de **apoio** ao recrutador. A nota organiza a leitura dos currículos, mas a decisão é sempre de uma pessoa.

---

## Como funciona

```mermaid
flowchart LR
    V[Descrição da vaga] --> R[1. Claude extrai requisitos<br/>obrigatórios e desejáveis]
    C[Currículos<br/>PDF / DOCX / TXT] --> E[2. Extração de texto]
    E --> A[3. Anonimização<br/>nome, e-mail, telefone, idade...]
    R --> AV
    A --> AV[4. Claude avalia cada requisito<br/>veredito + evidência literal]
    AV --> VE[5. Verificação das evidências<br/>em Python]
    VE --> N[6. Nota determinística<br/>em Python]
    N --> REL[Relatório HTML + CSV + JSON]
```

1. **Requisitos:** o Claude transforma o texto da vaga numa lista objetiva, separando *obrigatórios* de *desejáveis*, com peso de 1 a 3.
2. **Extração:** lê PDF (`pypdf`), DOCX (incluindo tabelas, comuns em currículos) e texto puro. Avisa quando o PDF é escaneado e precisa de OCR.
3. **Anonimização:** remove nome, e-mail, telefone, CPF, links, CEP, idade, data de nascimento e estado civil **antes** de enviar ao modelo.
4. **Avaliação:** para cada requisito, o Claude responde `atende`, `parcial` ou `nao_atende`, com um **trecho copiado literalmente** do currículo como evidência.
5. **Verificação:** o código confere se a evidência existe mesmo no currículo. Se o modelo "inventou", o veredito é rebaixado e um alerta aparece no relatório.
6. **Nota:** calculada em Python com regras fixas, e não pelo modelo.

## 💡 Decisões técnicas

| Decisão | Por quê |
|---|---|
| **Saída estruturada com `tool_choice` forçado** | O modelo é obrigado a responder no formato de um JSON Schema. Sem parsing frágil de texto. |
| **A IA dá vereditos; o Python calcula a nota** | Reprodutível, transparente e ajustável. Obrigatórios valem o dobro; `parcial` vale metade. |
| **Evidência literal + verificação** | Diminui alucinação: todo "atende" precisa apontar onde está no currículo, e o código confere. |
| **Anonimização antes do modelo** | LGPD (minimização de dados) e menos viés: nome, idade e estado civil não influenciam a avaliação. |
| **Proteção contra prompt injection** | O currículo vai entre tags `<curriculo>` e o prompt manda ignorar instruções escritas pelo candidato (há um exemplo disso em `exemplos/`). |
| **Paralelismo com limite** | Os currículos são avaliados em paralelo (`ThreadPoolExecutor`), com número de workers configurável para respeitar o rate limit. |
| **Retry com backoff exponencial** | Erros 429/529/5xx tentam de novo (2s, 4s, 8s); erros como 400 falham na hora. |
| **Falha isolada** | Um currículo ilegível vira um erro no relatório, sem derrubar a triagem inteira. |
| **Sem critérios discriminatórios** | O prompt proíbe criar requisitos sobre idade, gênero, origem etc., mesmo se a vaga mencionar. |

## 🚀 Como rodar

```bash
git clone https://github.com/Fepe132/triagem-curriculos-ia.git
cd triagem-curriculos-ia
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # Windows: copy .env.example .env
# coloque sua ANTHROPIC_API_KEY no .env

python -m triagem --vaga exemplos/vaga_estagio_ia.md --curriculos exemplos/curriculos
```

Saída:

```
Lendo a vaga e avaliando currículos com claude-sonnet-5-5...
  ✓ ana_souza.md                             nota  ...
  ...
Relatórios: saida/relatorio.html | saida/ranking.csv | saida/resultado.json
```

- `relatorio.html`: ranking com resumo, pontos fortes, lacunas, perguntas sugeridas para entrevista e a tabela de evidências por requisito.
- `ranking.csv`: abre no Excel (separador `;`).
- `resultado.json`: para integrar com outros sistemas.

A pasta `exemplos/` tem uma vaga e 5 currículos **fictícios**, em formatos diferentes, incluindo um com tentativa de prompt injection.

## ✅ Testes

```bash
pytest -v
ruff check .
```

São 26 testes, todos sem chamar a API (o cliente do Claude é substituído por um falso). Eles cobrem extração de PDF/DOCX/TXT, anonimização, verificação de evidências e alucinação, cálculo da nota, retry da API, triagem completa com paralelismo, isolamento de erros, ordenação e relatórios (incluindo escape de HTML).

## 📁 Estrutura

```
triagem/
├── extracao.py      # lê PDF, DOCX, TXT, MD
├── anonimizacao.py  # remove dados pessoais
├── prompts.py       # prompts + JSON Schemas das ferramentas
├── llm.py           # chamada ao Claude com tool_choice forçado e retry
├── agente.py        # extrair requisitos / avaliar currículo
├── pontuacao.py     # verificação de evidências e nota
├── pipeline.py      # orquestração e paralelismo
├── relatorio.py     # HTML, CSV, JSON
└── __main__.py      # linha de comando
```

## 🗺️ Próximos passos

- [ ] OCR para PDFs escaneados
- [ ] Interface web para subir vaga e currículos
- [ ] Cache por hash do currículo para não reavaliar o mesmo arquivo
- [ ] Conjunto de avaliação (evals) com currículos rotulados por recrutadores, para medir a concordância com a IA
- [ ] Uso da Batch API para triagens grandes com custo menor

---

Desenvolvido por **Luís Felipe Guimarães Silva**, em parceria com o Claude (Anthropic). Licença MIT.
