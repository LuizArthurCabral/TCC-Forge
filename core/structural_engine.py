"""
Motor Estrutural do TCC-Forge.

Responsável por:
1. Definir o grafo de dependências entre seções (Fase 4/5).
2. Bloquear o acesso a uma seção se seus pré-requisitos não foram cumpridos.
3. Validar coerência textual/estrutural via regras heurísticas + similaridade
   semântica usando Sentence-BERT (modelo padrão do trabalho:
   paraphrase-multilingual-MiniLM-L12-v2). Se o modelo não puder ser
   carregado (ex.: sem acesso à internet para baixar os pesos na primeira
   execução), o motor cai automaticamente para TF-IDF + cosseno, para que o
   sistema nunca fique inoperante.
4. Calcular cobertura de objetivos e o índice de coerência estrutural global.
"""

import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. GRAFO DE DEPENDÊNCIAS
# ---------------------------------------------------------------------------

ORDEM_SECOES = [
    ("PROBLEMA", "Problema de Pesquisa"),
    ("OBJETIVOS", "Objetivos"),
    ("METODOLOGIA", "Metodologia"),
    ("RESULTADOS", "Resultados"),
    ("CONCLUSAO", "Conclusão"),
]

# Grafo direcionado simples: cada seção depende da anterior estar VALIDADA
# ou PARCIAL (permite seguir com aviso, mas nunca a partir de NAO_INICIADA/RASCUNHO).
DEPENDENCIAS = {
    "PROBLEMA": [],
    "OBJETIVOS": ["PROBLEMA"],
    "METODOLOGIA": ["OBJETIVOS"],
    "RESULTADOS": ["METODOLOGIA"],
    "CONCLUSAO": ["RESULTADOS"],
}

STATUS_LIBERA_AVANCO = {"VALIDADA", "PARCIAL"}


def pode_acessar_secao(projeto, tipo_secao):
    """
    Verifica se as dependências de uma seção foram cumpridas.
    Retorna (bool_permitido, mensagem_se_bloqueado).
    """
    pre_requisitos = DEPENDENCIAS.get(tipo_secao, [])
    for pre in pre_requisitos:
        secao_pre = projeto.secoes.filter(tipo=pre).first()
        if not secao_pre or secao_pre.status not in STATUS_LIBERA_AVANCO:
            label = dict(ORDEM_SECOES)[tipo_secao]
            label_pre = dict(ORDEM_SECOES)[pre]
            return False, (
                f"{label} só pode ser definida após {label_pre.lower()} "
                f"estar validado(a)."
            )
    return True, None


# ---------------------------------------------------------------------------
# 2. MOTOR DE SIMILARIDADE SEMÂNTICA — Sentence-BERT (com fallback TF-IDF)
# ---------------------------------------------------------------------------

SBERT_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

_sbert_model = None          # cache do modelo carregado (lazy load)
_sbert_indisponivel = False  # marcado True se o carregamento falhar (ex: sem internet)

STOPWORDS_PT = [
    "a", "o", "os", "as", "de", "do", "da", "dos", "das", "em", "no", "na",
    "nos", "nas", "um", "uma", "uns", "umas", "e", "ou", "que", "com", "por",
    "para", "se", "ao", "aos", "à", "às", "é", "foi", "ser", "são", "sobre",
    "entre", "como", "mais", "menos", "sem", "seu", "sua", "seus", "suas",
    "este", "esta", "isso", "esse", "essa", "também", "já", "não", "pelo",
    "pela", "quando", "onde", "qual", "quais", "foram", "será", "seria",
]


def _get_sbert_model():
    """Carrega o modelo SBERT sob demanda (uma única vez por processo)."""
    global _sbert_model, _sbert_indisponivel
    if _sbert_model is not None or _sbert_indisponivel:
        return _sbert_model
    try:
        from sentence_transformers import SentenceTransformer
        _sbert_model = SentenceTransformer(SBERT_MODEL_NAME)
    except Exception as exc:  # sem internet na 1ª execução, modelo corrompido, etc.
        logger.warning(
            "Não foi possível carregar o modelo Sentence-BERT '%s' (%s). "
            "Usando fallback TF-IDF para similaridade semântica.",
            SBERT_MODEL_NAME, exc,
        )
        _sbert_indisponivel = True
        _sbert_model = None
    return _sbert_model


def _similaridade_tfidf(texto_a, texto_b):
    """Fallback: similaridade de cosseno via TF-IDF (stopwords PT removidas)."""
    textos = [texto_a or "", texto_b or ""]
    try:
        vect = TfidfVectorizer(stop_words=STOPWORDS_PT).fit_transform(textos)
        return float(cosine_similarity(vect[0:1], vect[1:2])[0][0])
    except ValueError:
        return 0.0


def similaridade(texto_a, texto_b):
    """
    Similaridade semântica entre dois textos (0.0 a 1.0), usando o modelo
    Sentence-BERT paraphrase-multilingual-MiniLM-L12-v2 como método principal.

    Cai automaticamente para TF-IDF + cosseno se o modelo SBERT não puder
    ser carregado (ex.: ambiente sem acesso à internet na primeira execução,
    já que o download dos pesos do modelo é feito sob demanda pela biblioteca
    sentence-transformers e fica em cache local depois).
    """
    a, b = (texto_a or "").strip(), (texto_b or "").strip()
    if not a or not b:
        return 0.0

    modelo = _get_sbert_model()
    if modelo is not None:
        embeddings = modelo.encode([a, b])
        return float(cosine_similarity([embeddings[0]], [embeddings[1]])[0][0])

    return _similaridade_tfidf(a, b)


def _backend_ativo():
    """Retorna qual motor de similaridade está de fato em uso ('sbert' ou 'tfidf')."""
    _get_sbert_model()  # garante que a tentativa de carga já ocorreu (idempotente)
    return "tfidf" if _sbert_indisponivel else "sbert"


# Limiares de decisão, um conjunto por backend, pois SBERT e TF-IDF têm
# distribuições de similaridade muito diferentes (cosseno SBERT tende a ficar
# numa faixa mais alta mesmo para frases pouco relacionadas, por efeito de
# anisotropia do espaço de embeddings; TF-IDF tende a ficar próximo de 0 para
# textos curtos sem sobreposição literal de palavras).
# IMPORTANTE: estes valores são um ponto de partida razoável da literatura —
# devem ser CALIBRADOS empiricamente (Fase 6 do documento) rodando pares de
# texto conhecidos como "coerente"/"incoerente" e ajustando os cortes até a
# classificação bater com o julgamento humano.
LIMIARES = {
    "sbert": {"coerencia_problema_objetivo": 0.45, "cobertura_coberto": 0.55, "cobertura_parcial": 0.35},
    "tfidf": {"coerencia_problema_objetivo": 0.08, "cobertura_coberto": 0.12, "cobertura_parcial": 0.02},
}


PALAVRAS_LACUNA = [
    "lacuna", "limitação", "não existe", "carência", "ausência",
    "insuficiente", "gap", "deficiência",
]

PALAVRAS_CONDICAO = [
    "sob", "considerando", "a partir de", "com base em", "condição",
    "variáveis", "quando", "diante de",
]


# ---------------------------------------------------------------------------
# 3. VALIDAÇÃO — ETAPA 1: PROBLEMA
# ---------------------------------------------------------------------------

def validar_problema(dados):
    """
    dados: dict com contexto, lacuna, justificativa, impacto, problema.
    Retorna (status, lista_de_alertas[dict(nivel, mensagem, sugestao)]).
    """
    alertas = []
    problema_txt = dados.get("problema", "") or ""
    lacuna_txt = dados.get("lacuna", "") or ""

    texto_completo = " ".join(dados.get(k, "") or "" for k in
                               ["contexto", "lacuna", "justificativa", "impacto", "problema"])

    if len(texto_completo.split()) < 25:
        alertas.append({
            "nivel": "ERRO",
            "mensagem": "O problema está descrito de forma muito breve para permitir avaliação de coerência.",
            "sugestao": "Detalhe contexto, lacuna e impacto com pelo menos algumas frases cada.",
        })

    contem_indicio_lacuna = any(p in (problema_txt + " " + lacuna_txt).lower() for p in PALAVRAS_LACUNA)
    if not contem_indicio_lacuna:
        alertas.append({
            "nivel": "AVISO",
            "mensagem": "Problema não contém indicação clara de lacuna científica.",
            "sugestao": (
                "O texto descreve um tema, mas não explicita qual limitação das "
                "abordagens atuais será enfrentada. Tente incluir termos como "
                "'lacuna', 'limitação atual' ou 'ausência de'."
            ),
        })

    if alertas and any(a["nivel"] == "ERRO" for a in alertas):
        status = "INCOERENTE"
    elif alertas:
        status = "PARCIAL"
    else:
        status = "VALIDADA"

    return status, alertas


# ---------------------------------------------------------------------------
# 4. VALIDAÇÃO — ETAPA 2: OBJETIVOS
# ---------------------------------------------------------------------------

def validar_objetivos(dados, dados_problema):
    """
    dados: dict com objetivo_geral, objetivos_especificos (lista de strings).
    dados_problema: dict da seção Problema, para checar coerência.
    """
    alertas = []
    objetivo_geral = dados.get("objetivo_geral", "") or ""
    especificos = dados.get("objetivos_especificos", []) or []

    if not objetivo_geral.strip():
        alertas.append({
            "nivel": "ERRO",
            "mensagem": "Objetivo geral não foi definido.",
            "sugestao": "Escreva o objetivo geral do trabalho antes de prosseguir.",
        })

    if len(especificos) < 2:
        alertas.append({
            "nivel": "AVISO",
            "mensagem": "Menos de dois objetivos específicos definidos.",
            "sugestao": "Recomenda-se detalhar ao menos 2-3 objetivos específicos mensuráveis.",
        })

    problema_txt = " ".join(dados_problema.get(k, "") or "" for k in
                             ["contexto", "lacuna", "justificativa", "impacto", "problema"])
    sim = similaridade(problema_txt, objetivo_geral)

    contem_condicao = any(p in objetivo_geral.lower() for p in PALAVRAS_CONDICAO)

    if sim < LIMIARES[_backend_ativo()]["coerencia_problema_objetivo"] or not contem_condicao:
        sugestao_auto = _sugerir_objetivo_condicionado(objetivo_geral)
        alertas.append({
            "nivel": "AVISO",
            "mensagem": (
                "O problema descreve uma lacuna específica, mas o objetivo geral "
                "não referencia claramente as condições/contexto dessa lacuna."
            ),
            "sugestao": (
                "Recomenda-se incluir condição e contexto. Sugestão automática: "
                f"\"{sugestao_auto}\""
            ),
        })

    if alertas and any(a["nivel"] == "ERRO" for a in alertas):
        status = "INCOERENTE"
    elif alertas:
        status = "PARCIAL"
    else:
        status = "VALIDADA"

    return status, alertas


def _sugerir_objetivo_condicionado(objetivo_geral):
    base = objetivo_geral.strip().rstrip(".")
    if not base:
        return "Desenvolver [sistema/artefato] capaz de [ação] sob condições de [contexto/variáveis]."
    return f"{base} sob condições de múltiplas variáveis contextuais relevantes ao problema."


# ---------------------------------------------------------------------------
# 5. VALIDAÇÃO — ETAPA 3: METODOLOGIA
# ---------------------------------------------------------------------------

TECNICAS_POR_PALAVRA_CHAVE = {
    "padrões latentes": ["clusterização", "clustering", "k-means", "análise de agrupamento"],
    "cluster": ["clusterização", "clustering", "k-means"],
    "correlação": ["regressão", "correlação de pearson", "análise de correlação"],
    "impacto": ["regressão", "análise de variância", "anova"],
    "classificação": ["classificação", "árvore de decisão", "random forest", "svm"],
    "predição": ["regressão", "aprendizado de máquina", "redes neurais"],
}


def validar_metodologia(dados, dados_objetivos):
    """
    dados: dict com tipo_pesquisa, base_dados, tecnicas (lista), metricas, estrategia_avaliacao.
    dados_objetivos: dict da seção Objetivos.
    """
    alertas = []
    obrigatorios = ["tipo_pesquisa", "base_dados", "tecnicas", "metricas", "estrategia_avaliacao"]
    faltando = [c for c in obrigatorios if not dados.get(c)]
    if faltando:
        alertas.append({
            "nivel": "ERRO",
            "mensagem": f"Campos obrigatórios não preenchidos: {', '.join(faltando)}.",
            "sugestao": "Preencha todos os campos da metodologia antes de validar.",
        })

    tecnicas = [t.lower() for t in (dados.get("tecnicas") or [])]
    especificos = dados_objetivos.get("objetivos_especificos", []) or []

    for objetivo in especificos:
        objetivo_lower = objetivo.lower()
        for chave, tecnicas_esperadas in TECNICAS_POR_PALAVRA_CHAVE.items():
            if chave in objetivo_lower:
                if not any(te in " ".join(tecnicas) for te in tecnicas_esperadas):
                    alertas.append({
                        "nivel": "AVISO",
                        "mensagem": (
                            f"Objetivo menciona \"{chave}\", mas nenhuma técnica de "
                            f"{tecnicas_esperadas[0]} foi declarada."
                        ),
                        "sugestao": f"Considere adicionar: {', '.join(tecnicas_esperadas)}.",
                    })

    if alertas and any(a["nivel"] == "ERRO" for a in alertas):
        status = "INCOERENTE"
    elif alertas:
        status = "PARCIAL"
    else:
        status = "VALIDADA"

    return status, alertas


# ---------------------------------------------------------------------------
# 6. GERAÇÃO ASSISTIDA CONDICIONADA (Metodologia)
# ---------------------------------------------------------------------------

def gerar_rascunho_metodologia(dados):
    obrigatorios = ["tipo_pesquisa", "base_dados", "tecnicas", "metricas", "estrategia_avaliacao"]
    faltando = [c for c in obrigatorios if not dados.get(c)]
    if faltando:
        nomes = {
            "tipo_pesquisa": "tipo de pesquisa", "base_dados": "base de dados",
            "tecnicas": "técnicas", "metricas": "métricas de avaliação",
            "estrategia_avaliacao": "estratégia de avaliação",
        }
        campo = nomes.get(faltando[0], faltando[0])
        return None, f"Não é possível gerar metodologia. {campo.capitalize()} não foi(ram) definido(a)(s)."

    tecnicas = ", ".join(dados["tecnicas"])
    texto = (
        f"Esta pesquisa caracteriza-se como {dados['tipo_pesquisa'].lower()}, "
        f"utilizando {dados['base_dados']} como base empírica. "
        f"Serão aplicadas as técnicas de {tecnicas} para análise dos dados, "
        f"avaliadas por meio de {dados['metricas']}, seguindo a estratégia de "
        f"{dados['estrategia_avaliacao']}."
    )
    return texto, None


# ---------------------------------------------------------------------------
# 7. COBERTURA DE OBJETIVOS (Resultados)
# ---------------------------------------------------------------------------

def calcular_cobertura_objetivos(objetivos_especificos, texto_resultados):
    """
    Para cada objetivo específico, classifica como Coberto / Parcial / Não coberto
    com base na similaridade semântica (SBERT, com fallback TF-IDF) com o texto
    de resultados.
    """
    cobertura = []
    limiares = LIMIARES[_backend_ativo()]
    for objetivo in objetivos_especificos:
        sim = similaridade(objetivo, texto_resultados or "")
        if sim >= limiares["cobertura_coberto"]:
            status = "COBERTO"
        elif sim >= limiares["cobertura_parcial"]:
            status = "PARCIAL"
        else:
            status = "NAO_COBERTO"
        cobertura.append({"objetivo": objetivo, "status": status, "similaridade": round(sim, 3)})
    return cobertura


# ---------------------------------------------------------------------------
# 8. VALIDAÇÃO GLOBAL
# ---------------------------------------------------------------------------

PESO_STATUS = {"VALIDADA": 1.0, "PARCIAL": 0.5, "INCOERENTE": 0.0, "NAO_INICIADA": 0.0, "RASCUNHO": 0.2}


def calcular_indice_estrutural(projeto):
    secoes = {s.tipo: s for s in projeto.secoes.all()}

    pesos_secoes = []
    for tipo, _ in ORDEM_SECOES:
        secao = secoes.get(tipo)
        status = secao.status if secao else "NAO_INICIADA"
        pesos_secoes.append(PESO_STATUS.get(status, 0.0))
    media_secoes = sum(pesos_secoes) / len(pesos_secoes) if pesos_secoes else 0.0

    # Cobertura de objetivos
    resultados_secao = secoes.get("RESULTADOS")
    objetivos_secao = secoes.get("OBJETIVOS")
    cobertura = []
    if resultados_secao and objetivos_secao:
        especificos = objetivos_secao.dados.get("objetivos_especificos", [])
        texto_resultados = resultados_secao.dados.get("texto", "")
        cobertura = calcular_cobertura_objetivos(especificos, texto_resultados)

    if cobertura:
        pontos = {"COBERTO": 1.0, "PARCIAL": 0.5, "NAO_COBERTO": 0.0}
        media_cobertura = sum(pontos[c["status"]] for c in cobertura) / len(cobertura)
    else:
        media_cobertura = 0.0

    # Dependências respeitadas: todas as seções alcançadas seguiram a ordem?
    dependencias_ok = True
    for tipo, _ in ORDEM_SECOES:
        permitido, _ = pode_acessar_secao(projeto, tipo)
        secao = secoes.get(tipo)
        if secao and secao.status != "NAO_INICIADA" and not permitido:
            dependencias_ok = False

    indice = round((media_secoes * 0.5) + (media_cobertura * 0.4) + ((1.0 if dependencias_ok else 0.0) * 0.1), 2)

    if indice >= 0.8:
        interpretacao = "Estrutura sólida com pequenas inconsistências." if indice < 1.0 else "Estrutura totalmente coerente."
    elif indice >= 0.5:
        interpretacao = "Estrutura com inconsistências moderadas — revisão recomendada."
    else:
        interpretacao = "Estrutura com incoerências significativas — revisão necessária antes de prosseguir."

    return {
        "indice_estrutural": indice,
        "cobertura_objetivos": cobertura,
        "consistencia_metodologica": round(media_secoes, 2),
        "dependencias_respeitadas": dependencias_ok,
        "interpretacao": interpretacao,
    }
