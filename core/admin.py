from django.contrib import admin
from .models import Projeto, Secao, Alerta, VersaoSecao, ValidacaoGlobal

admin.site.register(Projeto)
admin.site.register(Secao)
admin.site.register(Alerta)
admin.site.register(VersaoSecao)
admin.site.register(ValidacaoGlobal)
