from django.db import models
from django.urls import reverse


class Projeto(models.Model):
    """Representa um TCC em construção."""

    TIPO_PESQUISA_CHOICES = [
        ("EXPERIMENTAL", "Experimental"),
        ("EXPLORATORIO", "Exploratório"),
        ("DESCRITIVO", "Descritivo"),
        ("REVISAO_SISTEMATICA", "Revisão Sistemática"),
        ("DSR", "Design Science Research"),
        ("OUTRO", "Outro"),
    ]

    curso = models.CharField(max_length=200)
    area_tematica = models.CharField(max_length=200)
    linha_pesquisa = models.CharField(max_length=200)
    orientador = models.CharField(max_length=200, blank=True)
    tipo_pesquisa = models.CharField(max_length=30, choices=TIPO_PESQUISA_CHOICES)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.curso} - {self.area_tematica}"

    def get_absolute_url(self):
        return reverse("core:projeto_dashboard", args=[self.pk])

    def secao(self, tipo):
        """Retorna (ou cria) a seção de um dado tipo para este projeto."""
        secao, _ = Secao.objects.get_or_create(projeto=self, tipo=tipo)
        return secao

    def indicadores(self):
        """Retorna o status resumido de cada seção, na ordem do grafo."""
        from .structural_engine import ORDEM_SECOES

        resultado = []
        for tipo, label in ORDEM_SECOES:
            secao = self.secoes.filter(tipo=tipo).first()
            status = secao.status if secao else "NAO_INICIADA"
            resultado.append({"tipo": tipo, "label": label, "status": status})
        return resultado


class Secao(models.Model):
    """Uma seção do TCC (Problema, Objetivos, Metodologia, Resultados, Conclusão)."""

    TIPO_CHOICES = [
        ("PROBLEMA", "Problema de Pesquisa"),
        ("OBJETIVOS", "Objetivos"),
        ("METODOLOGIA", "Metodologia"),
        ("RESULTADOS", "Resultados"),
        ("CONCLUSAO", "Conclusão"),
    ]

    STATUS_CHOICES = [
        ("NAO_INICIADA", "Não iniciada"),
        ("RASCUNHO", "Rascunho"),
        ("VALIDADA", "✔ Validada"),
        ("PARCIAL", "⚠ Parcialmente alinhada"),
        ("INCOERENTE", "❌ Incoerente"),
    ]

    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="secoes")
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="NAO_INICIADA")

    # Campos genéricos de conteúdo estruturado (JSON), específicos por tipo de seção.
    dados = models.JSONField(default=dict, blank=True)

    texto_gerado = models.TextField(blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("projeto", "tipo")
        ordering = ["id"]

    def __str__(self):
        return f"{self.projeto} - {self.get_tipo_display()}"


class Alerta(models.Model):
    """Alerta de incoerência gerado pelo motor de validação para uma seção."""

    NIVEL_CHOICES = [
        ("INFO", "Informativo"),
        ("AVISO", "Aviso"),
        ("ERRO", "Erro"),
    ]

    secao = models.ForeignKey(Secao, on_delete=models.CASCADE, related_name="alertas")
    nivel = models.CharField(max_length=10, choices=NIVEL_CHOICES, default="AVISO")
    mensagem = models.TextField()
    sugestao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]


class VersaoSecao(models.Model):
    """Histórico de versões de uma seção (rastreabilidade)."""

    secao = models.ForeignKey(Secao, on_delete=models.CASCADE, related_name="versoes")
    dados_snapshot = models.JSONField()
    texto_snapshot = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]


class ValidacaoGlobal(models.Model):
    """Resultado da validação final de coerência global do projeto."""

    projeto = models.OneToOneField(Projeto, on_delete=models.CASCADE, related_name="validacao_global")
    indice_estrutural = models.FloatField()
    cobertura_objetivos = models.JSONField(default=list)
    consistencia_metodologica = models.FloatField()
    dependencias_respeitadas = models.BooleanField(default=True)
    relatorio = models.JSONField(default=dict)
    criado_em = models.DateTimeField(auto_now_add=True)
