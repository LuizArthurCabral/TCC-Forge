from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Perfil, Projeto

User = get_user_model()

class RegistroForm(UserCreationForm):
    tipo = forms.ChoiceField(choices=Perfil.TIPO_CHOICES, label="Você é")

    class Meta:
        model = User
        fields = ["username", "first_name", "email"]

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Perfil.objects.create(user=user, tipo=self.cleaned_data["tipo"])
        return user

class ProjetoForm(forms.ModelForm):

    class Meta:

        model = Projeto
        fields = ["curso", "area_tematica", "linha_pesquisa", "orientador", "tipo_pesquisa"]
        widgets = {
            "curso": forms.TextInput(attrs={"class": "input"}),
            "area_tematica": forms.TextInput(attrs={"class": "input"}),
            "linha_pesquisa": forms.TextInput(attrs={"class": "input"}),
            "tipo_pesquisa": forms.Select(attrs={"class": "input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["orientador"].queryset = User.objects.filter(perfil__tipo="PROFESSOR")
        self.fields["orientador"].required = False
        self.fields["orientador"].widget.attrs.update({"class": "input"})
        self.fields["orientador"].empty_label = "Selecione um orientador"

class ProblemaForm(forms.Form):
    contexto = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 3}))
    lacuna = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 3}), label="Lacuna identificada")
    justificativa = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 2}), label="Justificativa resumida")
    impacto = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 2}))
    problema = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 3}), label="Problema de pesquisa")


class ObjetivosForm(forms.Form):
    objetivo_geral = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 2}))
    objetivos_especificos = forms.CharField(
        widget=forms.Textarea(attrs={"class": "input", "rows": 4}),
        label="Objetivos específicos (um por linha)",
    )

    def clean_objetivos_especificos(self):
        raw = self.cleaned_data["objetivos_especificos"]
        linhas = [l.strip() for l in raw.splitlines() if l.strip()]
        return linhas


class MetodologiaForm(forms.Form):
    tipo_pesquisa = forms.CharField(widget=forms.TextInput(attrs={"class": "input"}))
    base_dados = forms.CharField(widget=forms.TextInput(attrs={"class": "input"}))
    tecnicas = forms.CharField(
        widget=forms.TextInput(attrs={"class": "input"}),
        label="Técnicas utilizadas (separadas por vírgula)",
    )
    metricas = forms.CharField(widget=forms.TextInput(attrs={"class": "input"}))
    estrategia_avaliacao = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 2}))

    def clean_tecnicas(self):
        raw = self.cleaned_data["tecnicas"]
        return [t.strip() for t in raw.split(",") if t.strip()]


class ResultadosForm(forms.Form):
    texto = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 6}), label="Texto de resultados")


class ConclusaoForm(forms.Form):
    texto = forms.CharField(widget=forms.Textarea(attrs={"class": "input", "rows": 6}), label="Texto de conclusão")
