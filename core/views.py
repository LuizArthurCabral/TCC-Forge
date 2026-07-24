"""IMPORTAÇÕES DA AUTENTICAÇÃO JWT"""
from django.contrib.auth import authenticate
from django.shortcuts import redirect, render
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.forms import AuthenticationForm
from rest_framework_simplejwt.exceptions import TokenError
from django.contrib.auth.decorators import login_required

from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from . import structural_engine as engine
from .forms import (ConclusaoForm, MetodologiaForm, ObjetivosForm,ProblemaForm, ProjetoForm, RegistroForm, ResultadosForm )
from .models import Alerta, Projeto, Secao, ValidacaoGlobal, VersaoSecao

def registro(request):
    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save()
            refresh = RefreshToken.for_user(user)

            response = redirect("core:home")
            response.set_cookie(
                settings.JWT_ACCESS_COOKIE, str(refresh.access_token),
                httponly=True, secure=settings.COOKIE_SECURE,
                samesite=settings.COOKIE_SAMESITE,
            )
            response.set_cookie(
                settings.JWT_REFRESH_COOKIE, str(refresh),
                httponly=True, secure=settings.COOKIE_SECURE,
                samesite=settings.COOKIE_SAMESITE,
            )
            messages.success(request, "Conta criada com sucesso!")
            return response
    else:
        form = RegistroForm()
    return render(request, "core/registro.html", {"form": form})


def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            refresh = RefreshToken.for_user(user)
            response = redirect("core:home")
            response.set_cookie(settings.JWT_ACCESS_COOKIE, str(refresh.access_token),httponly=True, secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE,)

            response.set_cookie(settings.JWT_REFRESH_COOKIE, str(refresh), httponly=True, secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)

            return response
    else:
        form = AuthenticationForm
    return render(request, "core/login.html", {"form": form})

def logout_view(request):
    refresh_cookie = request.COOKIES.get(settings.JWT_REFRESH_COOKIE)
    if refresh_cookie:
        try:
            RefreshToken(refresh_cookie).blacklist()
        except TokenError:
            pass
    response = redirect("core:login")
    response.delete_cookie(settings.JWT_ACCESS_COOKIE)
    response.delete_cookie(settings.JWT_REFRESH_COOKIE)
    return response




FORMS_POR_SECAO = {
    "PROBLEMA": ProblemaForm,
    "OBJETIVOS": ObjetivosForm,
    "METODOLOGIA": MetodologiaForm,
    "RESULTADOS": ResultadosForm,
    "CONCLUSAO": ConclusaoForm,
}

def _get_perfil(user):
    return getattr(user, "perfil", None)

@login_required
def home(request):
    perfil = _get_perfil(request.user)
    if perfil and perfil.is_professor:
        return redirect("core:painel_professor")
    
    projetos = Projeto.objects.order_by("-atualizado_em")
    return render(request, "core/home.html", {"projetos": projetos})

@login_required
def criar_projeto(request):
    perfil = _get_perfil(request.user)
    if perfil and perfil.is_professor:
        messages.error(request, "Contas de professor não criam TCCs, apenas acompanham.")
        return redirect("core:painel_professor")

    if request.method == "POST":
        form = ProjetoForm(request.POST)
        if form.is_valid():
            projeto = form.save(commit=False)
            projeto.aluno = request.user
            projeto.save
            messages.success(request, "Projeto criado. Vamos iniciar a estruturação.")
            return redirect("core:wizard_etapa", projeto_id=projeto.id, tipo="PROBLEMA")
    else:
        form = ProjetoForm()
    return render(request, "core/criar_projeto.html", {"form": form})

@login_required
def dashboard(request, projeto_id):
    projeto = get_object_or_404(Projeto, id=projeto_id)
    if not projeto.pode_acessar(request.user):
        messages.error(request, "Você não tem acesso a este projeto.")
        return redirect("core:home")
    
    perfil = _get_perfil(request.user)
    somente_leitura = bool(perfil and perfil.is_professor)

    projeto = get_object_or_404(Projeto, id=projeto_id)
    return render(request, "core/dashboard.html", {
        "projeto": projeto,
        "indicadores": projeto.indicadores(),
        "somente_leitura": somente_leitura,
        
    })

@login_required
def _dados_secao(projeto, tipo):
    secao = projeto.secoes.filter(tipo=tipo).first()
    return secao.dados if secao else {}

@login_required
def wizard_etapa(request, projeto_id, tipo):
    projeto = get_object_or_404(Projeto, id=projeto_id)
       
    if not projeto.pode_acessar(request.user):
        messages.error(request, "Você não tem acesso a este projeto.")
        return redirect("core:home")

    if projeto.aluno_id != request.user.id and not request.user.is_staff:
        messages.info(request, "Apenas o aluno responsável pode editar esta seção. Você está em modo de acompanhamento.")
        return redirect("core:dashboard", projeto_id=projeto.id)   
    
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

@login_required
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

@login_required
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

@login_required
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

@login_required
def exportar(request, projeto_id, formato):
    from .export import exportar_docx, exportar_relatorio_pdf

    projeto = get_object_or_404(Projeto, id=projeto_id)
    if formato == "docx":
        return exportar_docx(projeto)
    elif formato == "relatorio":
        return exportar_relatorio_pdf(projeto)
    messages.error(request, "Formato de exportação inválido.")
    return redirect("core:dashboard", projeto_id=projeto.id)


@login_required
def painel_professor(request):
    perfil = _get_perfil(request.user)
    if not (perfil and perfil.is_professor) and not request.user.is_staff:
        messages.error(request, "Área exclusiva para orientadores.")
        return redirect("core:home")

    projetos = Projeto.objects.filter(orientador=request.user).order_by("-atualizado_em")

    resumo = []
    for p in projetos:
        validacao = getattr(p, "validacao_global", None)
        resumo.append({
            "projeto": p,
            "indicadores": p.indicadores(),
            "indice_estrutural": validacao.indice_estrutural if validacao else None,
        })

    return render(request, "core/painel_professor.html", {"resumo": resumo})