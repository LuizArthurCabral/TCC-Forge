from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("registro/", views.registro, name="registro"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("professor/", views.painel_professor, name="painel_professor"),
    path("novo/", views.criar_projeto, name="criar_projeto"),
    path("projeto/<int:projeto_id>/", views.dashboard, name="dashboard"),
    path("projeto/<int:projeto_id>/etapa/<str:tipo>/", views.wizard_etapa, name="wizard_etapa"),
    path("projeto/<int:projeto_id>/etapa/<str:tipo>/validar/", views.validar_secao, name="validar_secao"),
    path("projeto/<int:projeto_id>/etapa/<str:tipo>/gerar/", views.gerar_rascunho, name="gerar_rascunho"),
    path("projeto/<int:projeto_id>/validar-tudo/", views.validar_estrutura_completa, name="validar_estrutura_completa"),
    path("projeto/<int:projeto_id>/exportar/<str:formato>/", views.exportar, name="exportar"),

]   
