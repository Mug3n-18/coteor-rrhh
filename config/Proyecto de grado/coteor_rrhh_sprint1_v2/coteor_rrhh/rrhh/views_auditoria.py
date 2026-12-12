from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from django.views.generic import ListView
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .mixins import GrupoRequeridoMixin
from .models import Auditoria


def _fecha(valor):
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        return None


def filtrar(params):
    """Filtros: q (acción), usuario, tabla, desde, hasta. Usa rangos de fecha (sin __date: no exige tablas de zona horaria en MySQL)."""
    qs = Auditoria.objects.select_related("usuario")
    q = params.get("q", "").strip()
    if q:
        qs = qs.filter(accion__icontains=q)
    if params.get("usuario", "").isdigit():
        qs = qs.filter(usuario_id=int(params["usuario"]))
    if params.get("tabla"):
        qs = qs.filter(tabla_afectada=params["tabla"])
    desde, hasta = _fecha(params.get("desde")), _fecha(params.get("hasta"))
    tz = timezone.get_current_timezone()
    if desde:
        qs = qs.filter(fecha__gte=timezone.make_aware(datetime.combine(desde, time.min), tz))
    if hasta:
        qs = qs.filter(fecha__lt=timezone.make_aware(datetime.combine(hasta + timedelta(days=1), time.min), tz))
    return qs


class AuditoriaListView(LoginRequiredMixin, GrupoRequeridoMixin, ListView):
    grupos_permitidos = ("Admin",)
    paginate_by = 25
    context_object_name = "registros"

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["rrhh/auditoria/_tabla.html"]
        return ["rrhh/auditoria/list.html"]

    def get_queryset(self):
        return filtrar(self.request.GET)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        g = self.request.GET
        ctx.update(
            q=g.get("q", ""), usuario_sel=g.get("usuario", ""), tabla_sel=g.get("tabla", ""),
            desde=g.get("desde", ""), hasta=g.get("hasta", ""),
            usuarios=User.objects.filter(auditorias__isnull=False).distinct().order_by("username"),
            tablas=Auditoria.objects.order_by().values_list("tabla_afectada", flat=True).distinct(),
            qs_base=urlencode({k: g.get(k, "") for k in ("q", "usuario", "tabla", "desde", "hasta")}),
        )
        return ctx


class AuditoriaExcelView(LoginRequiredMixin, GrupoRequeridoMixin, ListView):
    """Exporta a Excel los registros filtrados (máximo 10.000)."""
    grupos_permitidos = ("Admin",)

    def get(self, request, *args, **kwargs):
        wb = Workbook()
        ws = wb.active
        ws.title = "Auditoría"
        for i, t in enumerate(["Fecha", "Usuario", "Acción", "Tabla", "ID registro", "IP"], start=1):
            c = ws.cell(row=1, column=i, value=t)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0A2540")
        for a in filtrar(request.GET)[:10000]:
            ws.append([timezone.localtime(a.fecha).strftime("%d/%m/%Y %H:%M:%S"), a.usuario.username, a.accion,
                       a.tabla_afectada, a.registro_id, a.ip or ""])
        for col, w in zip("ABCDEF", (20, 16, 70, 18, 12, 16)):
            ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"
        resp = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="auditoria.xlsx"'
        wb.save(resp)
        return resp
