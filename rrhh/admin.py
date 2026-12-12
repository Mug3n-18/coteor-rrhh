from django.contrib import admin

from .models import (AguinaldoPrima, Asistencia, Auditoria, Empleado, Finiquito,
                     Permiso, Planilla, PlanillaDetalle)


class SoloLectura(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    list_display = ("nombre_completo", "cedula", "cargo", "tipo_contrato", "estado")
    list_filter = ("estado", "tipo_contrato", "afp")
    search_fields = ("nombre1", "apellido1", "apellido2", "cedula", "email")

    def has_delete_permission(self, request, obj=None):
        return False  # baja lógica: nunca delete()


@admin.register(Asistencia)
class AsistenciaAdmin(admin.ModelAdmin):
    list_display = ("empleado", "fecha", "hrs_trab", "hrs_ext")
    list_filter = ("fecha",)


@admin.register(Permiso)
class PermisoAdmin(admin.ModelAdmin):
    list_display = ("empleado", "tipo", "fecha_inicio", "fecha_fin", "estado")
    list_filter = ("estado", "tipo")


@admin.register(Planilla)
class PlanillaAdmin(SoloLectura):  # no editable manualmente
    list_display = ("__str__", "total_ganado", "total_descuentos", "liquido_pagable", "generado_por")


@admin.register(PlanillaDetalle)
class PlanillaDetalleAdmin(SoloLectura):
    list_display = ("planilla", "empleado", "total_ganado", "liquido_pagable")


@admin.register(AguinaldoPrima)
class AguinaldoPrimaAdmin(admin.ModelAdmin):
    list_display = ("empleado", "gestion", "tipo", "liquido_pagable")


@admin.register(Finiquito)
class FiniquitoAdmin(admin.ModelAdmin):
    list_display = ("empleado", "fecha_retiro", "total_pagar")


@admin.register(Auditoria)
class AuditoriaAdmin(SoloLectura):
    list_display = ("fecha", "usuario", "accion", "tabla_afectada", "ip")
    list_filter = ("tabla_afectada", "usuario")
