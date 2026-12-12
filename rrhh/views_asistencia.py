from datetime import date
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, ListView, UpdateView

from .forms import MESES, AsistenciaForm
from .mixins import empleado_de_usuario
from .models import Asistencia, Empleado


def parse_periodo(params):
    """(anio, mes) desde GET; si es inválido usa el mes actual."""
    hoy = timezone.localdate()
    try:
        anio, mes = int(params.get("anio", hoy.year)), int(params.get("mes", hoy.month))
        if 1 <= mes <= 12 and 2000 <= anio <= 2100:
            return anio, mes
    except (TypeError, ValueError):
        pass
    return hoy.year, hoy.month


class AsistenciaListView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    """Admin/Gerente: todos los empleados (solo lectura el Gerente). Empleado: solo la suya."""
    paginate_by = 25
    context_object_name = "registros"

    def test_func(self):
        u = self.request.user
        return u.has_perm("rrhh.view_asistencia") or (
            u.has_perm("rrhh.ver_mi_asistencia") and empleado_de_usuario(u) is not None)

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["rrhh/asistencia/_tabla.html"]
        return ["rrhh/asistencia/list.html"]

    def get_queryset(self):
        u, get = self.request.user, self.request.GET
        self.ver_todos = u.has_perm("rrhh.view_asistencia")
        self.anio, self.mes = parse_periodo(get)
        primero = date(self.anio, self.mes, 1)
        siguiente = date(self.anio + (self.mes == 12), self.mes % 12 + 1, 1)
        qs = Asistencia.objects.select_related("empleado").filter(fecha__gte=primero, fecha__lt=siguiente)
        if self.ver_todos:
            self.empleado_sel = get.get("empleado", "")
            if self.empleado_sel.isdigit():
                qs = qs.filter(empleado_id=int(self.empleado_sel))
            self.q = get.get("q", "").strip()
            for t in self.q.split():
                filtro = (Q(empleado__nombre1__icontains=t) | Q(empleado__nombre2__icontains=t)
                          | Q(empleado__apellido1__icontains=t) | Q(empleado__apellido2__icontains=t))
                if u.has_perm("rrhh.ver_datos_sensibles"):  # el CI solo es buscable si se puede ver
                    filtro |= Q(empleado__cedula__icontains=t)
                qs = qs.filter(filtro)
        else:
            self.empleado_sel, self.q = "", ""
            qs = qs.filter(empleado=empleado_de_usuario(u))
        return qs.order_by("empleado__apellido1", "empleado__apellido2", "empleado__nombre1", "fecha")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        totales = self.object_list.aggregate(
            dias=Count("id"), trab=Sum("hrs_trab"), ext=Sum("hrs_ext"), noc=Sum("hrs_nocturnas"))
        ctx.update(
            ver_todos=self.ver_todos, anio=self.anio, mes=self.mes, q=self.q, empleado_sel=self.empleado_sel,
            mes_nombre=dict(MESES)[self.mes], meses=MESES, totales=totales,
            qs_base=urlencode({"q": self.q, "empleado": self.empleado_sel, "mes": self.mes, "anio": self.anio}),
        )
        if self.ver_todos:
            ctx["empleados"] = Empleado.objects.all()
        return ctx


class AsistenciaFormMixin:
    model = Asistencia
    form_class = AsistenciaForm
    template_name = "rrhh/asistencia/form.html"

    def get_success_url(self):
        a = self.object
        return reverse("asistencia_list") + "?" + urlencode(
            {"empleado": a.empleado_id, "mes": a.fecha.month, "anio": a.fecha.year})

    def form_valid(self, form):
        response = super().form_valid(form)
        a = self.object
        messages.success(self.request, f"Asistencia guardada: {a.hrs_trab} h trabajadas, "
                                       f"{a.hrs_ext} h extra, {a.hrs_nocturnas} h nocturnas.")
        return response


class AsistenciaCreateView(AsistenciaFormMixin, LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = "rrhh.add_asistencia"
    extra_context = {"titulo": "Registrar asistencia"}


class AsistenciaUpdateView(AsistenciaFormMixin, LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = "rrhh.change_asistencia"
    extra_context = {"titulo": "Editar asistencia"}
