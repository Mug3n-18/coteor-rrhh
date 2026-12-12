from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import F, Q
from django.utils import timezone
from django.views.generic import ListView

from .models import Empleado


class ContratoListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """Sin modelo nuevo: usa Empleado.tipo_contrato / fecha_fin_contrato."""
    permission_required = "rrhh.view_empleado"
    paginate_by = 15
    context_object_name = "empleados"

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["rrhh/contrato/_tabla.html"]
        return ["rrhh/contrato/list.html"]

    def get_queryset(self):
        get = self.request.GET
        qs = Empleado.objects.filter(estado="ACTIVO")
        self.tipo = get.get("tipo", "")
        if self.tipo in dict(Empleado.CONTRATO):
            qs = qs.filter(tipo_contrato=self.tipo)
        self.alerta = get.get("alerta") == "1"
        if self.alerta:  # por vencer + vencidos
            limite = timezone.localdate() + timedelta(days=settings.DIAS_ALERTA_CONTRATO)
            qs = qs.exclude(tipo_contrato="Indefinido").filter(fecha_fin_contrato__lte=limite)
        self.q = get.get("q", "").strip()
        for t in self.q.split():
            qs = qs.filter(Q(nombre1__icontains=t) | Q(nombre2__icontains=t)
                           | Q(apellido1__icontains=t) | Q(apellido2__icontains=t))
        return qs.order_by(F("fecha_fin_contrato").asc(nulls_last=True), "apellido1", "nombre1")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        hoy = timezone.localdate()
        activos = Empleado.objects.filter(estado="ACTIVO").exclude(tipo_contrato="Indefinido")
        ctx.update(
            tipo=self.tipo, alerta=self.alerta, q=self.q, tipos=Empleado.CONTRATO,
            n_por_vencer=activos.filter(fecha_fin_contrato__range=(
                hoy, hoy + timedelta(days=settings.DIAS_ALERTA_CONTRATO))).count(),
            n_vencidos=activos.filter(fecha_fin_contrato__lt=hoy).count(),
            dias_alerta=settings.DIAS_ALERTA_CONTRATO,
            qs_base=urlencode({"q": self.q, "tipo": self.tipo, "alerta": "1" if self.alerta else ""}),
        )
        return ctx
