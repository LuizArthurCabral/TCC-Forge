# TCC-Forge — Protótipo Funcional (MVP)

Sistema de apoio à estruturação e coerência de TCCs, construído em Django.

## Como rodar

### Opção A — Docker (recomendado, evita configurar Python/venv)

```bash
docker compose up --build
```

Acesse `http://127.0.0.1:8000/`.

- O modelo SBERT (`paraphrase-multilingual-MiniLM-L12-v2`) é baixado do Hugging Face
  na primeira vez que uma validação semântica é chamada — então o **primeiro** acesso
  ao formulário de Objetivos ou Resultados pode demorar alguns segundos a mais.
  Depois disso fica em cache (volume `sbert_cache`), inclusive entre reinícios do container.
- Se o container não tiver acesso à internet (ex.: rede corporativa restrita), o sistema
  detecta a falha e usa automaticamente o fallback TF-IDF — não trava.
- Para criar um superusuário (acessar `/admin/`):
  ```bash
  docker compose exec web python manage.py createsuperuser
  ```
- Para parar: `Ctrl+C` ou `docker compose down` (use `docker compose down -v` se quiser
  também apagar o cache do modelo e recomeçar do zero).

### Opção B — Python local (venv)

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # opcional, para acessar /admin/
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`.

## O que está implementado (testado ponta a ponta)

- **Tela inicial** — criar novo TCC / abrir existente
- **Cadastro do projeto** — curso, área, linha de pesquisa, orientador, tipo de pesquisa
- **Grafo de dependências estruturais** — Problema → Objetivos → Metodologia → Resultados → Conclusão, com **bloqueio real** de navegação fora de ordem
- **Etapa 1 — Problema**: validação por regras (extensão do texto + indício de lacuna científica), com alerta e sugestão
- **Etapa 2 — Objetivos**: verificação de coerência Problema↔Objetivo via similaridade TF-IDF + sugestão automática de reformulação condicionada
- **Etapa 3 — Metodologia**: cruzamento Objetivos específicos ↔ Técnicas declaradas (ex: "padrões latentes" exige técnica de clusterização)
- **Geração assistida condicionada**: gera rascunho da metodologia *apenas* a partir das entradas estruturadas; bloqueia se faltar dado obrigatório
- **Painel de Indicadores Estruturais** — status de cada seção (✔ / ⚠ / ❌)
- **Cobertura de Objetivos** — classifica cada objetivo específico como Coberto / Parcial / Não coberto a partir do texto de Resultados
- **Validação Final (Índice de Coerência Estrutural)** — combina status das seções, cobertura de objetivos e respeito às dependências num índice de 0 a 1, com interpretação textual
- **Exportação** — DOCX estruturado do TCC e relatório técnico de validação (DOCX)
- **Rastreabilidade** — versionamento de cada seção salvo a cada alteração (`VersaoSecao`)
- **Django Admin** — todos os modelos registrados para inspeção/edição direta

## Decisões técnicas registradas (para a Fase 5 do seu documento)

1. **Sentence-BERT multilíngue** (`paraphrase-multilingual-MiniLM-L12-v2`) para
   similaridade semântica, com **fallback automático para TF-IDF + cosseno**
   caso o modelo não possa ser baixado (ex.: primeira execução sem internet —
   a biblioteca `sentence-transformers` baixa os pesos do Hugging Face Hub e
   os mantém em cache local depois disso). O sistema nunca fica inoperante
   por falta de conexão. Os limiares de decisão (`LIMIARES` em
   `structural_engine.py`) são adaptados automaticamente ao backend ativo,
   pois as duas técnicas têm escalas de similaridade muito diferentes.
   **Atenção**: os valores de limiar são um ponto de partida da literatura —
   calibre-os com pares de texto reais do seu domínio antes da avaliação
   final (Fase 6).
2. **Stopwords em português customizadas**: TfidfVectorizer do scikit-learn não inclui
   lista de stopwords em PT nativamente; sem isso, textos curtos (típicos de seções de TCC)
   geravam falsos positivos de similaridade.
3. **Grafo de dependências como dicionário simples** (`DEPENDENCIAS` em `structural_engine.py`)
   em vez de biblioteca de grafos (networkx): a estrutura é uma cadeia linear, não justifica
   a dependência extra. Pode evoluir para grafo real se o modelo ficar não-linear (ex.: TCCs
   com múltiplos objetivos que dependem de metodologias distintas).
4. **python-docx** para exportação (em vez de gerar PDF diretamente): mais simples de manter;
   conversão para PDF real pode ser adicionada via LibreOffice headless se necessário.

## O que NÃO está implementado ainda (fora do escopo de 1 semana)

- Autenticação/multiusuário (login de aluno/orientador)
- Avaliação com usuários reais (Fase 6 do seu documento — estudo de caso)
- Geração assistida para outras seções além de Metodologia
- Exportação em PDF nativo (atualmente DOCX)
- Interface mais refinada (CSS é funcional, não passou por design review)

## Estrutura do projeto

```
core/
  models.py            # Projeto, Secao, Alerta, VersaoSecao, ValidacaoGlobal
  structural_engine.py # Grafo de dependências + motor de validação (o "cérebro" do sistema)
  forms.py              # Formulários de cada etapa do wizard
  views.py               # Wizard, validação, exportação
  export.py               # Geração de DOCX (estruturado e relatório técnico)
  templates/core/           # Templates HTML
```
