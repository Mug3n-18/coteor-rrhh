from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import DeleteView, DetailView, FormView, ListView

from . import services
from .exports import planilla_a_excel
from .forms import PlanillaGenerarForm
from .models import Planilla
from .utils import MESES_ES


class PlanillaListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = "rrhh.view_planilla"
    paginate_by = 12
    context_object_name = "planillas"
    template_name = "rrhh/planilla/list.html"

    def get_queryset(self):
        return (Planilla.objects.select_related("generado_por").annotate(n_empleados=Count("detalles"))
                .order_by("-anio", "-mes", "tipo"))


class PlanillaCreateView(LoginRequiredMixin, PermissionRequiredMixin, FormView):
    """Solo Admin. La planilla NO se edita a mano: se genera con services.generar_planilla()."""
    permission_required = "rrhh.generar_planilla"
    form_class = PlanillaGenerarForm
    template_name = "rrhh/planilla/form.html"

    def form_valid(self, form):
        d = form.cleaned_data
        try:
            self.planilla = services.generar_planilla(int(d["mes"]), d["anio"], d["tipo"], self.request.user)
        except services.PlanillaError as ex:
            form.add_error(None, str(ex))
            return self.form_invalid(form)
        messages.success(self.request, f"Planilla de {MESES_ES[self.planilla.mes]} {self.planilla.anio} generada.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("planilla_detail", args=[self.planilla.pk])


class PlanillaDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = "rrhh.view_planilla"
    model = Planilla
    template_name = "rrhh/planilla/detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.object
        ctx["detalles"] = p.detalles.select_related("empleado")
        ctx["periodo"] = f"{MESES_ES[p.mes]} {p.anio}"
        ctx["patronales"] = services.aportes_patronales(p.total_ganado)
        return ctx


@permission_required("rrhh.view_planilla", raise_exception=True)
def planilla_excel(request, pk):
    p = get_object_or_404(Planilla.objects.select_related("generado_por"), pk=pk)
    contenido = planilla_a_excel(p, mostrar_ci=request.user.has_perm("rrhh.ver_datos_sensibles"))
    nombre = f"planilla_{p.anio}-{p.mes:02d}_{p.tipo.replace(' ', '_')}.xlsx"
    resp = HttpResponse(contenido, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(nombre)}"
    return resp


class PlanillaDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Solo para regenerar una planilla generada por error (queda registrado en Auditoría)."""
    permission_required = "rrhh.delete_planilla"
    model = Planilla
    template_name = "rrhh/planilla/confirm_delete.html"
    success_url = reverse_lazy("planilla_list")

    def form_valid(self, form):
        messages.success(self.request, "Planilla eliminada. Ya puedes generarla de nuevo.")
        return super().form_valid(form)
