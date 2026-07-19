import io
from django.http import HttpResponse
from docx import Document
from docx.shared import Pt

from . import structural_engine as engine


def exportar_docx(projeto):
    doc = Document()
    doc.add_heading(f"{projeto.curso} — {projeto.area_tematica}", level=0)

    meta = doc.add_paragraph()
    meta.add_run(f"Linha de pesquisa: {projeto.linha_pesquisa}\n").italic = True
    meta.add_run(f"Orientador: {projeto.orientador or 'não informado'}\n").italic = True
    meta.add_run(f"Tipo de pesquisa: {projeto.get_tipo_pesquisa_display()}").italic = True

    secoes_ordem = [
        ("PROBLEMA", "1. Problema de Pesquisa"),
        ("OBJETIVOS", "2. Objetivos"),
        ("METODOLOGIA", "3. Metodologia"),
        ("RESULTADOS", "4. Resultados"),
        ("CONCLUSAO", "5. Conclusão"),
    ]

    for tipo, titulo in secoes_ordem:
        secao = projeto.secoes.filter(tipo=tipo).first()
        doc.add_heading(titulo, level=1)
        if not secao or not secao.dados:
            doc.add_paragraph("[Seção ainda não preenchida]")
            continue

        if tipo == "PROBLEMA":
            for campo, label in [("contexto", "Contexto"), ("lacuna", "Lacuna identificada"),
                                  ("justificativa", "Justificativa"), ("impacto", "Impacto"),
                                  ("problema", "Problema de pesquisa")]:
                doc.add_paragraph(f"{label}: {secao.dados.get(campo, '')}")
        elif tipo == "OBJETIVOS":
            doc.add_paragraph(f"Objetivo geral: {secao.dados.get('objetivo_geral', '')}")
            doc.add_paragraph("Objetivos específicos:")
            for o in secao.dados.get("objetivos_especificos", []):
                doc.add_paragraph(o, style="List Bullet")
        elif tipo == "METODOLOGIA":
            texto = secao.texto_gerado or ""
            if texto:
                doc.add_paragraph(texto)
            else:
                for campo, label in [("tipo_pesquisa", "Tipo de pesquisa"), ("base_dados", "Base de dados"),
                                      ("metricas", "Métricas"), ("estrategia_avaliacao", "Estratégia de avaliação")]:
                    doc.add_paragraph(f"{label}: {secao.dados.get(campo, '')}")
                doc.add_paragraph("Técnicas: " + ", ".join(secao.dados.get("tecnicas", [])))
        else:
            doc.add_paragraph(secao.dados.get("texto", ""))

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.read(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="tcc_{projeto.id}_estruturado.docx"'
    return response


def exportar_relatorio_pdf(projeto):
    """
    Relatório técnico de validação. Gerado como DOCX (convertido para PDF
    seria um passo adicional via LibreOffice se necessário no deploy real).
    """
    resultado = engine.calcular_indice_estrutural(projeto)

    doc = Document()
    doc.add_heading("Relatório Técnico de Validação — TCC-Forge", level=0)
    doc.add_paragraph(f"Projeto: {projeto.curso} — {projeto.area_tematica}")

    doc.add_heading("Índice Estrutural", level=1)
    p = doc.add_paragraph()
    run = p.add_run(f"{resultado['indice_estrutural']}")
    run.font.size = Pt(20)
    run.bold = True
    doc.add_paragraph(resultado["interpretacao"])

    doc.add_heading("Cobertura de Objetivos", level=1)
    if resultado["cobertura_objetivos"]:
        table = doc.add_table(rows=1, cols=2)
        hdr = table.rows[0].cells
        hdr[0].text, hdr[1].text = "Objetivo Específico", "Status"
        status_label = {"COBERTO": "✔ Coberto", "PARCIAL": "⚠ Parcial", "NAO_COBERTO": "❌ Não coberto"}
        for c in resultado["cobertura_objetivos"]:
            row = table.add_row().cells
            row[0].text = c["objetivo"]
            row[1].text = status_label[c["status"]]
    else:
        doc.add_paragraph("Seção de resultados ainda não avaliada.")

    doc.add_heading("Alertas Encontrados", level=1)
    alertas_existentes = False
    for secao in projeto.secoes.all():
        for alerta in secao.alertas.all():
            alertas_existentes = True
            doc.add_paragraph(f"[{secao.get_tipo_display()}] {alerta.get_nivel_display()}: {alerta.mensagem}")
            if alerta.sugestao:
                doc.add_paragraph(f"  Sugestão: {alerta.sugestao}")
    if not alertas_existentes:
        doc.add_paragraph("Nenhum alerta pendente.")

    doc.add_heading("Consistência Metodológica", level=1)
    doc.add_paragraph(str(resultado["consistencia_metodologica"]))

    doc.add_heading("Dependências Respeitadas", level=1)
    doc.add_paragraph("Sim" if resultado["dependencias_respeitadas"] else "Não")

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.read(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="relatorio_validacao_{projeto.id}.docx"'
    return response
