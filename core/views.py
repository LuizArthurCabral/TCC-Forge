from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from . import structural_engine as engine
from .forms import (ConclusaoForm, MetodologiaForm, ObjetivosForm,
                     ProblemaForm, ProjetoForm, ResultadosForm)
from .models import Alerta, Projeto, Secao, ValidacaoGlobal, VersaoSecao

FORMS_POR_SECAO = {
    "PROBLEMA": ProblemaForm,
    "OBJETIVOS": ObjetivosForm,
    "METODOLOGIA": MetodologiaForm,
    "RESULTADOS": ResultadosForm,
    "CONCLUSAO": ConclusaoForm,
}


def home(request):
    projetos = Projeto.objects.order_by("-atualizado_em")
    return render(request, "core/home.html", {"projetos": projetos})


def criar_projeto(request):
    if request.method == "POST":
        form = ProjetoForm(request.POST)
        if form.is_valid():
            projeto = form.save()
            messages.success(request, "Projeto criado. Vamos iniciar a estruturação.")
            return redirect("core:wizard_etapa", projeto_id=projeto.id, tipo="PROBLEMA")
    else:
        form = ProjetoForm()
    return render(request, "core/criar_projeto.html", {"form": form})


def dashboard(request, projeto_id):
    projeto = get_object_or_404(Projeto, id=projeto_id)
    return render(request, "core/dashboard.html", {
        "projeto": projeto,
        "indicadores": projeto.indicadores(),
    })


def _dados_secao(projeto, tipo):
    secao = projeto.secoes.filter(tipo=tipo).first()
    return secao.dados if secao else {}


def wizard_etapa(request, projeto_id, tipo):
    projeto = get_object_or_404(Projeto, id=projeto_id)

    permitido, motivo_bloqueio = engine.pode_acessar_secao(projeto, tipo)
    if not permitido:
        messages.error(request, motivo_bloqueio)
        return redirect("core:dashboard", projeto_id=projeto.id)

    secao = projeto.secao(tipo)
    FormClass = FORMS_POR_SECAO[tipo]

    if request.method == "POST":
        form = FormClass(request.POST, initial=secao.dados)
        if form.is_valid():
            secao.dados = form.cleaned_data
            secao.status = "RASCUNHO"
            secao.save()
            VersaoSecao.objects.create(secao=secao, dados_snapshot=secao.dados)
            return redirect("core:validar_secao", projeto_id=projeto.id, tipo=tipo)
    else:
        form = FormClass(initial=secao.dados)

    return render(request, "core/wizard_etapa.html", {
        "projeto": projeto,
        "secao": secao,
        "form": form,
        "tipo": tipo,
        "ordem_secoes": engine.ORDEM_SECOES,
    })


def validar_secao(request, projeto_id, tipo):
    projeto = get_object_or_404(Projeto, id=projeto_id)
    secao = projeto.secao(tipo)

    if tipo == "PROBLEMA":
        status, alertas = engine.validar_problema(secao.dados)
    elif tipo == "OBJETIVOS":
        dados_problema = _dados_secao(projeto, "PROBLEMA")
        status, alertas = engine.validar_objetivos(secao.dados, dados_problema)
    elif tipo == "METODOLOGIA":
        dados_objetivos = _dados_secao(projeto, "OBJETIVOS")
        status, alertas = engine.validar_metodologia(secao.dados, dados_objetivos)
    elif tipo == "RESULTADOS":
        objetivos = _dados_secao(projeto, "OBJETIVOS").get("objetivos_especificos", [])
        cobertura = engine.calcular_cobertura_objetivos(objetivos, secao.dados.get("texto", ""))
        nao_cobertos = [c for c in cobertura if c["status"] == "NAO_COBERTO"]
        alertas = []
        if nao_cobertos:
            alertas.append({
                "nivel": "AVISO",
                "mensagem": f"{len(nao_cobertos)} objetivo(s) específico(s) não foi(ram) abordado(s) nos resultados.",
                "sugestao": "Revise a seção de resultados para cobrir: " + "; ".join(c["objetivo"] for c in nao_cobertos),
            })
        status = "VALIDADA" if not nao_cobertos else "PARCIAL"
    else:  # CONCLUSAO
        status, alertas = "VALIDADA", []

    secao.status = status
    secao.save()

    secao.alertas.all().delete()
    for a in alertas:
        Alerta.objects.create(secao=secao, nivel=a["nivel"], mensagem=a["mensagem"], sugestao=a.get("sugestao", ""))

    return render(request, "core/resultado_validacao.html", {
        "projeto": projeto, "secao": secao, "alertas": alertas, "tipo": tipo,
    })


def gerar_rascunho(request, projeto_id, tipo):
    projeto = get_object_or_404(Projeto, id=projeto_id)
    secao = projeto.secao(tipo)

    if tipo == "METODOLOGIA":
        texto, erro = engine.gerar_rascunho_metodologia(secao.dados)
        if erro:
            messages.error(request, erro)
        else:
            secao.texto_gerado = texto
            secao.save()
            messages.success(request, "Rascunho gerado com sucesso a partir das entradas estruturadas.")

    return redirect("core:wizard_etapa", projeto_id=projeto.id, tipo=tipo)


def validar_estrutura_completa(request, projeto_id):
    projeto = get_object_or_404(Projeto, id=projeto_id)
    resultado = engine.calcular_indice_estrutural(projeto)

    ValidacaoGlobal.objects.update_or_create(
        projeto=projeto,
        defaults={
            "indice_estrutural": resultado["indice_estrutural"],
            "cobertura_objetivos": resultado["cobertura_objetivos"],
            "consistencia_metodologica": resultado["consistencia_metodologica"],
            "dependencias_respeitadas": resultado["dependencias_respeitadas"],
            "relatorio": resultado,
        },
    )

    return render(request, "core/validacao_global.html", {"projeto": projeto, "resultado": resultado})


def exportar(request, projeto_id, formato):
    from .export import exportar_docx, exportar_relatorio_pdf

    projeto = get_object_or_404(Projeto, id=projeto_id)
    if formato == "docx":
        return exportar_docx(projeto)
    elif formato == "relatorio":
        return exportar_relatorio_pdf(projeto)
    messages.error(request, "Formato de exportação inválido.")
    return redirect("core:dashboard", projeto_id=projeto.id)
