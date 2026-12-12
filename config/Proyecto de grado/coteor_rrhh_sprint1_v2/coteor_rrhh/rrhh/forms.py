from django import forms
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import services

from .models import AguinaldoPrima, Asistencia, Empleado, Finiquito, Permiso, Planilla

MESES = [(i, n) for i, n in enumerate(
    ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
     "Septiembre", "Octubre", "Noviembre", "Diciembre"], start=1)]


def fecha_widget():
    return forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})


class BootstrapFormMixin:
    """Aplica clases Bootstrap 5 a todos los widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = "form-select"
            elif isinstance(w, forms.FileInput):
                w.attrs["class"] = "form-control"
            else:
                w.attrs["class"] = "form-control"


class EmpleadoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Empleado
        # `estado` se cambia solo con Dar de baja / Reactivar; `usuario` desde el admin
        exclude = ["usuario", "estado"]
        widgets = {
            "fecha_ingreso": fecha_widget(),
            "fecha_nac": fecha_widget(),
            "fecha_fin_contrato": fecha_widget(),
            "foto": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def clean_cedula(self):
        cedula = self.cleaned_data["cedula"].strip()
        if not cedula.isdigit():
            raise ValidationError("La cédula debe contener solo números.")
        if Empleado.objects.filter(cedula=cedula).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ya existe un empleado con esta cédula.")
        return cedula

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Empleado.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ya existe un empleado con este correo.")
        return email

    def clean_fecha_nac(self):
        f = self.cleaned_data["fecha_nac"]
        if f > timezone.localdate():
            raise ValidationError("La fecha de nacimiento no puede ser futura.")
        return f

    def clean_fecha_ingreso(self):
        f = self.cleaned_data["fecha_ingreso"]
        if f > timezone.localdate():
            raise ValidationError("La fecha de ingreso no puede ser futura.")
        return f

    def clean_sueldo_basico(self):
        s = self.cleaned_data["sueldo_basico"]
        if s <= 0:
            raise ValidationError("El sueldo básico debe ser mayor a 0.")
        return s

    def clean(self):
        data = super().clean()
        tipo, fin, ingreso = data.get("tipo_contrato"), data.get("fecha_fin_contrato"), data.get("fecha_ingreso")
        if tipo in ("Plazo Fijo", "Obra") and not fin:
            self.add_error("fecha_fin_contrato", "Requerida para contratos a Plazo Fijo u Obra.")
        if tipo == "Indefinido" and fin:
            self.add_error("fecha_fin_contrato", "Un contrato Indefinido no tiene fecha de fin.")
        if fin and ingreso and fin < ingreso:
            self.add_error("fecha_fin_contrato", "No puede ser anterior a la fecha de ingreso.")
        return data


class AsistenciaForm(BootstrapFormMixin, forms.ModelForm):
    """Las horas (trabajadas, extra, nocturnas) se calculan en services.py; no se digitan."""

    class Meta:
        model = Asistencia
        fields = ["empleado", "fecha", "hora_ingreso", "hora_salida", "observacion"]
        widgets = {
            "fecha": fecha_widget(),
            "hora_ingreso": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "hora_salida": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "observacion": forms.Textarea(attrs={"rows": 2}),
        }
        error_messages = {
            NON_FIELD_ERRORS: {
                "unique_together": "Ya existe una asistencia registrada para este empleado en esa fecha.",
            }
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        filtro = Q(estado="ACTIVO")
        if self.instance.pk:  # al editar, conservar al empleado aunque haya sido dado de baja
            filtro |= Q(pk=self.instance.empleado_id)
        self.fields["empleado"].queryset = Empleado.objects.filter(filtro)
        if not self.instance.pk:
            self.fields["fecha"].initial = timezone.localdate()

    def clean_fecha(self):
        fecha = self.cleaned_data["fecha"]
        if fecha > timezone.localdate():
            raise ValidationError("No se puede registrar asistencia en una fecha futura.")
        return fecha

    def clean(self):
        data = super().clean()
        emp, fecha = data.get("empleado"), data.get("fecha")
        ingreso, salida = data.get("hora_ingreso"), data.get("hora_salida")
        if emp and fecha and fecha < emp.fecha_ingreso:
            self.add_error("fecha", f"Es anterior a la fecha de ingreso del empleado ({emp.fecha_ingreso:%d/%m/%Y}).")
        if ingreso and salida and ingreso == salida:
            self.add_error("hora_salida", "La hora de salida debe ser distinta a la de ingreso.")
        return data

    def save(self, commit=True):
        asistencia = super().save(commit=False)
        services.aplicar_calculos(asistencia)
        if commit:
            asistencia.save()
            services.recalcular_hrs_ext_semana(asistencia.empleado, asistencia.fecha)
            # si al editar cambió de empleado o de semana, recalcular también la semana anterior
            ant_emp, ant_fecha = self.initial.get("empleado"), self.initial.get("fecha")
            if ant_emp and ant_fecha and (ant_emp != asistencia.empleado_id
                                          or services.inicio_semana(ant_fecha) != services.inicio_semana(asistencia.fecha)):
                services.recalcular_hrs_ext_semana(Empleado.objects.get(pk=ant_emp), ant_fecha)
            asistencia.refresh_from_db()
        return asistencia


class PermisoForm(BootstrapFormMixin, forms.ModelForm):
    """`dias` se calcula solo (fecha_fin - fecha_inicio + 1); el estado inicial es Pendiente."""

    class Meta:
        model = Permiso
        fields = ["empleado", "tipo", "fecha_inicio", "fecha_fin", "motivo", "con_goce"]
        widgets = {
            "fecha_inicio": fecha_widget(),
            "fecha_fin": fecha_widget(),
            "motivo": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["empleado"].queryset = Empleado.objects.filter(estado="ACTIVO")

    def clean(self):
        data = super().clean()
        emp, ini, fin = data.get("empleado"), data.get("fecha_inicio"), data.get("fecha_fin")
        if ini and fin:
            if fin < ini:
                self.add_error("fecha_fin", "La fecha fin no puede ser menor que la fecha de inicio.")
            elif emp:
                cruzados = Permiso.objects.filter(empleado=emp, fecha_inicio__lte=fin, fecha_fin__gte=ini) \
                    .exclude(estado="Rechazado").exclude(pk=self.instance.pk)
                if cruzados.exists():
                    raise ValidationError("El empleado ya tiene un permiso (pendiente o aprobado) que se cruza con esas fechas.")
                self.instance.dias = services.calcular_dias_permiso(ini, fin)
        return data


class PlanillaGenerarForm(BootstrapFormMixin, forms.Form):
    mes = forms.ChoiceField(choices=MESES)
    anio = forms.IntegerField(min_value=2000, max_value=2100, label="Año")
    tipo = forms.ChoiceField(choices=Planilla.TIPOS)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = timezone.localdate()
        self.fields["mes"].initial = hoy.month
        self.fields["anio"].initial = hoy.year

    def clean(self):
        data = super().clean()
        mes, anio, tipo = data.get("mes"), data.get("anio"), data.get("tipo")
        if mes and anio and tipo:
            mes, hoy = int(mes), timezone.localdate()
            if (anio, mes) > (hoy.year, hoy.month):
                raise ValidationError("No se puede generar la planilla de un mes futuro.")
            if Planilla.objects.filter(mes=mes, anio=anio, tipo=tipo).exists():
                raise ValidationError(f"Ya existe planilla de {dict(MESES)[mes]} {anio} ({tipo}).")
            data["mes"] = mes
        return data


class AguinaldoPrimaForm(BootstrapFormMixin, forms.ModelForm):
    """Último sueldo y montos se calculan en services.py. Los días se calculan solos (1-ene a 31-dic = 360)."""

    class Meta:
        model = AguinaldoPrima
        fields = ["empleado", "gestion", "tipo", "dias_trabajados", "porcentaje_utilidad"]
        labels = {"dias_trabajados": "Días trabajados (opcional)", "porcentaje_utilidad": "% de utilidad (solo Prima)"}
        error_messages = {NON_FIELD_ERRORS: {
            "unique_together": "Ya existe un cálculo de este tipo para este empleado en esa gestión."}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        filtro = Q(estado="ACTIVO")
        if self.instance.pk:  # al editar, conservar al empleado aunque ya esté INACTIVO
            filtro |= Q(pk=self.instance.empleado_id)
        self.fields["empleado"].queryset = Empleado.objects.filter(filtro)
        self.fields["gestion"].initial = timezone.localdate().year
        self.fields["dias_trabajados"].required = False
        self.fields["dias_trabajados"].help_text = "Déjalo vacío para calcularlo desde la fecha de ingreso (año de 360 días)."
        self.fields["porcentaje_utilidad"].required = False
        self.fields["porcentaje_utilidad"].help_text = "100 = Prima completa (25% del sueldo); 50 = la mitad. Obligatorio para la Prima."

    def clean_gestion(self):
        g = self.cleaned_data["gestion"]
        if not 2000 <= g <= timezone.localdate().year:
            raise ValidationError("Indica una gestión válida (no futura).")
        return g

    def clean_dias_trabajados(self):
        d = self.cleaned_data.get("dias_trabajados")
        if d is not None and not 1 <= d <= 360:
            raise ValidationError("Debe estar entre 1 y 360.")
        return d

    def clean_porcentaje_utilidad(self):
        p = self.cleaned_data.get("porcentaje_utilidad")
        if p is not None and not 0 <= p <= 100:
            raise ValidationError("Debe estar entre 0 y 100.")
        return p

    def clean(self):
        data = super().clean()
        emp, gestion, tipo, pct = (data.get("empleado"), data.get("gestion"), data.get("tipo"),
                                   data.get("porcentaje_utilidad"))
        if tipo == "Prima" and pct is None:
            self.add_error("porcentaje_utilidad", "Requerido para calcular la Prima.")
        elif emp and gestion and tipo and not self.errors:
            dias, sueldo = data.get("dias_trabajados"), None
            if self.instance.pk:
                misma = emp.pk == self.instance.empleado_id
                if misma:
                    sueldo = self.instance.ultimo_sueldo  # al editar se conserva el último sueldo registrado
                if dias == self.instance.dias_trabajados and (not misma or gestion != self.instance.gestion):
                    dias = None  # cambió de empleado/gestión: no arrastrar los días anteriores
            try:
                self._calculo = services.calcular_aguinaldo_prima(emp, gestion, tipo, pct, dias, sueldo)
            except ValueError as ex:
                raise ValidationError(str(ex))
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        for campo, valor in self._calculo.items():
            setattr(obj, campo, valor)
        if commit:
            obj.save()
        return obj


class FiniquitoForm(BootstrapFormMixin, forms.ModelForm):
    porcentaje_utilidad = forms.DecimalField(
        label="% de utilidad para la Prima proporcional", min_value=0, max_value=100, initial=100,
        max_digits=5, decimal_places=2,
        help_text="100 = prima proporcional completa (25% del sueldo); 0 = la empresa no tuvo utilidades.")

    class Meta:
        model = Finiquito
        fields = ["empleado", "fecha_retiro", "motivo"]
        widgets = {"fecha_retiro": fecha_widget(), "motivo": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["empleado"].queryset = Empleado.objects.filter(estado="ACTIVO")

    def clean_fecha_retiro(self):
        f = self.cleaned_data["fecha_retiro"]
        if f > timezone.localdate():
            raise ValidationError("La fecha de retiro no puede ser futura.")
        return f

    def clean(self):
        data = super().clean()
        emp, f = data.get("empleado"), data.get("fecha_retiro")
        if emp and f and f < emp.fecha_ingreso:
            self.add_error("fecha_retiro", "No puede ser anterior a la fecha de ingreso del empleado.")
        return data

    @transaction.atomic
    def save(self, commit=True):
        fin = super().save(commit=False)
        calc = services.calcular_finiquito(fin.empleado, fin.fecha_retiro, self.cleaned_data["porcentaje_utilidad"])
        for campo in ("aguinaldo_proporcional", "prima_proporcional", "indemnizacion", "total_pagar"):
            setattr(fin, campo, calc[campo])
        if commit:
            fin.save()
            emp = fin.empleado  # al generar el finiquito el empleado pasa a INACTIVO (sin borrar nada)
            emp.estado = "INACTIVO"
            emp._audit_accion = "Dio de baja (finiquito)"
            emp.save(update_fields=["estado"])
        return fin
