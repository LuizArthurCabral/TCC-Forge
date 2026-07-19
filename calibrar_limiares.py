"""
Script de calibração dos limiares de similaridade semântica do TCC-Forge.

COMO USAR:
    python calibrar_limiares.py

O que faz:
    1. Roda um conjunto de pares de texto EXEMPLO (editáveis abaixo) através
       do motor de similaridade real (SBERT, ou TF-IDF se o modelo não puder
       ser baixado).
    2. Mostra a similaridade calculada para cada par, separando pares que
       você classificou como "deveria ser considerado coerente/coberto" dos
       que "não deveria".
    3. Sugere limiares (pontos de corte) com base na maior separação possível
       entre os dois grupos.

IMPORTANTE:
    Edite as listas PARES_PROBLEMA_OBJETIVO e PARES_OBJETIVO_RESULTADO abaixo
    com frases reais do SEU trabalho (ou de TCCs simulados) antes de rodar —
    quanto mais realistas os exemplos, melhor a calibração. Inclua tanto
    pares que você julga coerentes/cobertos quanto pares que você julga
    incoerentes/não cobertos, pra termos os dois lados da fronteira.
"""

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tccforge.settings")
django.setup()

from core import structural_engine as engine  # noqa: E402


# ---------------------------------------------------------------------------
# EDITE AQUI: pares de exemplo (texto_a, texto_b, esperado_coerente: bool)
# ---------------------------------------------------------------------------

PARES_PROBLEMA_OBJETIVO = [
    # (problema, objetivo_geral, esperado_coerente)
    (
        "Há uma lacuna evidente: ausência de ferramentas que validem coerência "
        "estrutural automaticamente em TCCs, considerando múltiplas variáveis "
        "socioeconômicas dos estudantes.",
        "Desenvolver um sistema capaz de analisar o desempenho no ENADE sob "
        "condições de múltiplas variáveis socioeconômicas.",
        True,
    ),
    (
        "Há uma lacuna evidente: ausência de ferramentas que validem coerência "
        "estrutural automaticamente em TCCs.",
        "Desenvolver um sistema para análise de desempenho no ENADE.",
        False,  # objetivo não menciona condição/contexto da lacuna
    ),
    (
        "Estudantes têm dificuldade de estruturar revisões sistemáticas de "
        "literatura por falta de ferramentas de apoio.",
        "Construir uma ferramenta de apoio à condução de revisões sistemáticas "
        "sob o protocolo PRISMA.",
        True,
    ),
    (
        "Estudantes têm dificuldade de estruturar revisões sistemáticas de "
        "literatura por falta de ferramentas de apoio.",
        "Desenvolver um aplicativo de receitas culinárias saudáveis.",
        False,  # completamente fora de contexto
    ),
]

PARES_OBJETIVO_RESULTADO = [
    # (objetivo_especifico, texto_resultados, esperado_coberto)
    (
        "Identificar padrões latentes nos dados",
        "Os resultados mostraram a identificação de padrões latentes claros via "
        "clusterização K-Means, revelando três perfis distintos de desempenho.",
        True,
    ),
    (
        "Comparar tipos de instituição",
        "Os resultados mostraram a identificação de padrões latentes claros via "
        "clusterização K-Means, revelando três perfis distintos de desempenho.",
        False,  # resultado não fala nada sobre tipos de instituição
    ),
    (
        "Avaliar impacto de renda familiar no desempenho",
        "Foi possível avaliar o impacto de renda familiar sobre o desempenho no "
        "ENADE, com correlação significativa observada entre as variáveis.",
        True,
    ),
    (
        "Comparar desempenho entre regiões do país",
        "A análise de clusterização revelou padrões latentes de desempenho "
        "relacionados a variáveis socioeconômicas dos estudantes.",
        False,
    ),
]


def _linha(texto, largura=60):
    texto = texto.strip().replace("\n", " ")
    return texto[:largura] + ("…" if len(texto) > largura else "")


def rodar_grupo(nome, pares):
    print(f"\n=== {nome} ===")
    print(f"Backend ativo: {engine._backend_ativo().upper()}\n")

    coerentes, incoerentes = [], []
    for a, b, esperado in pares:
        sim = engine.similaridade(a, b)
        (coerentes if esperado else incoerentes).append(sim)
        marca = "✔ esperado coerente" if esperado else "✘ esperado incoerente"
        print(f"[{sim:.3f}] {marca}")
        print(f"   A: {_linha(a)}")
        print(f"   B: {_linha(b)}\n")

    if coerentes and incoerentes:
        min_coerente = min(coerentes)
        max_incoerente = max(incoerentes)
        print(f"Menor similaridade entre pares COERENTES: {min_coerente:.3f}")
        print(f"Maior similaridade entre pares INCOERENTES: {max_incoerente:.3f}")
        if min_coerente > max_incoerente:
            sugestao = round((min_coerente + max_incoerente) / 2, 3)
            print(f"✔ Boa separação! Limiar sugerido: {sugestao}")
        else:
            print(
                "⚠ Os grupos se sobrepõem com estes exemplos — considere adicionar "
                "mais pares ou textos mais distintos antes de fixar um limiar."
            )
    else:
        print("Inclua pelo menos um par coerente e um incoerente para receber uma sugestão.")


if __name__ == "__main__":
    rodar_grupo("PROBLEMA ↔ OBJETIVO (coerência)", PARES_PROBLEMA_OBJETIVO)
    rodar_grupo("OBJETIVO ↔ RESULTADOS (cobertura)", PARES_OBJETIVO_RESULTADO)

    print(
        "\nDepois de rodar com SEUS próprios exemplos (edite as listas no topo "
        "deste arquivo), atualize o dicionário LIMIARES em "
        "core/structural_engine.py com os valores sugeridos."
    )
