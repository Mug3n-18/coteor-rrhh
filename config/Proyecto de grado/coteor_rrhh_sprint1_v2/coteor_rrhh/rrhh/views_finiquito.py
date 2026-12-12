from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView

from . import services
from .forms import FiniquitoForm
from .models import Finiquito


class FiniquitoListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = "rrhh.view_finiquito"
    paginate_by = 20
    context_object_name = "finiquitos"
    template_name = "rrhh/finiquito/list.html"
    queryset = Finiquito.objects.select_related("empleado").order_by("-fecha_retiro")


class FiniquitoCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = "rrhh.add_finiquito"
    model = Finiquito
    form_class = FiniquitoForm
    template_name = "rrhh/finiquito/form.html"

    def get_success_url(self):
        return reverse("finiquito_detail", args=[self.object.pk])

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Finiquito generado. {self.object.empleado.nombre_completo} pasó a INACTIVO "
                                       "(su historial se conserva).")
        return response


class FiniquitoDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = "rrhh.view_finiquito"
    model = Finiquito
    template_name = "rrhh/finiquito/detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        f = self.object
        # solo para mostrar: años trabajados y días de la gestión (el % de prima ya está dentro de los montos guardados)
        calc = services.calcular_finiquito(f.empleado, f.fecha_retiro, 0)
        ctx.update(anios=calc["anios_trabajados"], dias_gestion=calc["dias_gestion"])
        return ctx
