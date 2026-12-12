from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from .utils import anios_completos, calcular_edad


def no_futura(valor):
    if valor and valor > timezone.localdate():
        raise ValidationError("La fecha no puede ser futura.")


solo_digitos = RegexValidator(r"^\d+$", "La cédula debe contener solo números.")


class Empleado(models.Model):
    SEXO = [("M", "Masculino"), ("F", "Femenino")]
    ESTADO_CIVIL = [("Soltero", "Soltero"), ("Casado", "Casado"),
                    ("Divorciado", "Divorciado"), ("Viudo", "Viudo")]
    EXTENSIONES = [(c, c) for c in ("LP", "CB", "SC", "OR", "PT", "CH", "TJ", "BE", "PD")]
    AFP = [("PREVISION", "Previsión"), ("FUTURO", "Futuro")]
    CONTRATO = [("Indefinido", "Indefinido"), ("Plazo Fijo", "Plazo Fijo"), ("Obra", "Obra")]
    ESTADO = [("ACTIVO", "Activo"), ("INACTIVO", "Inactivo")]
    TIPO_PERSONAL = [("PRODUCTIVO", "Productivo"), ("NO PRODUCTIVO", "No productivo")]

    # Vínculo opcional con el login (necesario para request.user.empleado)
    usuario = models.OneToOneField(User, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="empleado")

    fecha_ingreso = models.DateField(validators=[no_futura])
    apellido1 = models.CharField("Apellido paterno", max_length=50)
    apellido2 = models.CharField("Apellido materno", max_length=50, blank=True)
    nombre1 = models.CharField("Primer nombre", max_length=50)
    nombre2 = models.CharField("Segundo nombre", max_length=50, blank=True)
    fecha_nac = models.DateField("Fecha de nacimiento", validators=[no_futura])
    lugar_nacimiento = models.CharField(max_length=100)
    cedula = models.CharField("Cédula de identidad", max_length=15, unique=True,
                              validators=[solo_digitos])
    extension = models.CharField("Extensión", max_length=5, choices=EXTENSIONES)
    sexo = models.CharField(max_length=1, choices=SEXO)
    estado_civil = models.CharField(max_length=20, choices=ESTADO_CIVIL)
    direccion = models.CharField("Dirección", max_length=200)
    ciudad = models.CharField(max_length=100)
    provincia = models.CharField(max_length=100)
    afp = models.CharField("AFP", max_length=20, choices=AFP)
    email = models.EmailField(unique=True)
    telefono = models.CharField("Teléfono", max_length=20)
    sueldo_basico = models.DecimalField("Sueldo básico (Bs)", max_digits=10, decimal_places=2)
    cargo = models.CharField(max_length=100)
    tipo_contrato = models.CharField(max_length=20, choices=CONTRATO)
    fecha_fin_contrato = models.DateField(null=True, blank=True)
    estado = models.CharField(max_length=10, choices=ESTADO, default="ACTIVO")
    # Añadido (Sprint 3): define en cuál planilla (PRODUCTIVO / NO PRODUCTIVO) entra el empleado
    tipo_personal = models.CharField("Tipo de personal", max_length=20, choices=TIPO_PERSONAL, default="PRODUCTIVO")
    foto = models.ImageField(upload_to="empleados/fotos/", null=True, blank=True)

    class Meta:
        ordering = ["apellido1", "apellido2", "nombre1"]
        permissions = [
            ("ver_dashboard", "Puede ver el dashboard"),
            ("ver_datos_sensibles", "Puede ver CI completa y dirección"),
            ("dar_baja_empleado", "Puede dar de baja / reactivar empleados"),
        ]

    def __str__(self):
        return f"{self.nombre_completo} ({self.cedula})"

    @property
    def edad(self):
        """Siempre calculada; nunca se guarda."""
        return calcular_edad(self.fecha_nac)

    @property
    def antiguedad_anios(self):
        return anios_completos(self.fecha_ingreso)

    @property
    def nombre_completo(self):
        partes = [self.apellido1, self.apellido2, self.nombre1, self.nombre2]
        return " ".join(p for p in partes if p)

    @property
    def esta_activo(self):
        return self.estado == "ACTIVO"

    @property
    def dias_restantes(self):
        """Días hasta el fin de contrato (None si es Indefinido o no tiene fecha)."""
        if self.tipo_contrato == "Indefinido" or not self.fecha_fin_contrato:
            return None
        return (self.fecha_fin_contrato - timezone.localdate()).days

    @property
    def estado_contrato(self):
        """SIN_VENCIMIENTO | SIN_FECHA | VENCIDO | POR_VENCER | VIGENTE"""
        if self.tipo_contrato == "Indefinido":
            return "SIN_VENCIMIENTO"
        d = self.dias_restantes
        if d is None:
            return "SIN_FECHA"
        if d < 0:
            return "VENCIDO"
        if d <= settings.DIAS_ALERTA_CONTRATO:
            return "POR_VENCER"
        return "VIGENTE"

    def contrato_por_vencer(self, dias=None):
        dias = settings.DIAS_ALERTA_CONTRATO if dias is None else dias
        d = self.dias_restantes
        return d is not None and 0 <= d <= dias

    def clean(self):
        if self.fecha_fin_contrato and self.fecha_ingreso and self.fecha_fin_contrato < self.fecha_ingreso:
            raise ValidationError({"fecha_fin_contrato": "No puede ser anterior a la fecha de ingreso."})

    def delete(self, *args, **kwargs):
        raise ValidationError('Los empleados no se eliminan: use "Dar de baja" (estado INACTIVO).')


class Asistencia(models.Model):
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="asistencias")
    fecha = models.DateField()
    hora_ingreso = models.TimeField()
    hora_salida = models.TimeField()
    hrs_trab = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    hrs_ext = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    hrs_nocturnas = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    dominical_x2 = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    dominical_x3 = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    observacion = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha"]
        unique_together = [("empleado", "fecha")]
        permissions = [("ver_mi_asistencia", "Puede ver su propia asistencia")]

    def __str__(self):
        return f"{self.empleado.nombre_completo} - {self.fecha}"


class Permiso(models.Model):
    TIPOS = [("Vacaciones", "Vacaciones"), ("Baja Medica", "Baja Médica"),
             ("Permiso Personal", "Permiso Personal"), ("Licencia", "Licencia")]
    ESTADOS = [("Pendiente", "Pendiente"), ("Aprobado", "Aprobado"), ("Rechazado", "Rechazado")]

    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="permisos")
    tipo = models.CharField(max_length=20, choices=TIPOS)
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    dias = models.IntegerField()
    motivo = models.TextField()
    estado = models.CharField(max_length=10, choices=ESTADOS, default="Pendiente")
    aprobado_por = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="permisos_aprobados")
    # Añadido (no está en el Excel): necesario para "restar en planilla si es sin goce"
    con_goce = models.BooleanField("Con goce de haber", default=True)

    class Meta:
        ordering = ["-fecha_inicio"]
        permissions = [("aprobar_permiso", "Puede aprobar o rechazar permisos")]

    def __str__(self):
        return f"{self.empleado.nombre_completo} - {self.tipo} ({self.estado})"

    def clean(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError({"fecha_fin": "La fecha fin no puede ser menor que la fecha de inicio."})

    def save(self, *args, **kwargs):
        if self.fecha_inicio and self.fecha_fin:  # `dias` nunca se digita
            self.dias = (self.fecha_fin - self.fecha_inicio).days + 1
        super().save(*args, **kwargs)


class Planilla(models.Model):
    TIPOS = [("PRODUCTIVO", "Productivo"), ("NO PRODUCTIVO", "No productivo")]

    mes = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    anio = models.IntegerField()
    tipo = models.CharField(max_length=20, choices=TIPOS)
    total_ganado = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_descuentos = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    liquido_pagable = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    generado_por = models.ForeignKey(User, on_delete=models.PROTECT, related_name="planillas")
    fecha_generacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-anio", "-mes"]
        unique_together = [("mes", "anio", "tipo")]
        permissions = [
            ("generar_planilla", "Puede generar planillas"),
            ("ver_reportes", "Puede ver y exportar reportes"),
        ]

    def __str__(self):
        return f"Planilla {self.mes:02d}/{self.anio} - {self.tipo}"


class PlanillaDetalle(models.Model):
    planilla = models.ForeignKey(Planilla, on_delete=models.CASCADE, related_name="detalles")
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="planillas")
    haber_basico = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    bono_antiguedad = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    horas_extras = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    recargo_nocturno = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    horas_extras_domingo = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    domingos_trabajados = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_ganado = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    jubilacion_10 = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    riesgo_comun_171 = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    comision_afp_05 = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    aporte_solidario_05 = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    rc_iva = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    liquido_pagable = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    # Añadidos (Sprint 3): transparencia del descuento por permisos sin goce
    dias_sin_goce = models.IntegerField(default=0)
    descuento_sin_goce = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        unique_together = [("planilla", "empleado")]
        ordering = ["empleado__apellido1", "empleado__apellido2", "empleado__nombre1"]
        permissions = [
            ("ver_mi_recibo", "Puede ver su propio recibo de sueldo"),
            ("ver_todos_recibos", "Puede ver los recibos de todos los empleados"),
        ]

    def __str__(self):
        return f"{self.planilla} - {self.empleado.nombre_completo}"


class AguinaldoPrima(models.Model):
    TIPOS = [("Aguinaldo", "Aguinaldo"), ("Prima", "Prima")]

    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="aguinaldos_primas")
    gestion = models.IntegerField("Gestión")
    tipo = models.CharField(max_length=10, choices=TIPOS)
    ultimo_sueldo = models.DecimalField(max_digits=10, decimal_places=2)
    monto_bruto = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    impuesto_13 = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    liquido_pagable = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dias_trabajados = models.IntegerField()
    porcentaje_utilidad = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    class Meta:
        unique_together = [("empleado", "gestion", "tipo")]
        verbose_name = "Aguinaldo / Prima"
        verbose_name_plural = "Aguinaldos y Primas"

    def __str__(self):
        return f"{self.tipo} {self.gestion} - {self.empleado.nombre_completo}"


class Finiquito(models.Model):
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="finiquitos")
    fecha_retiro = models.DateField()
    motivo = models.TextField()
    aguinaldo_proporcional = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    prima_proporcional = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    indemnizacion = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_pagar = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return f"Finiquito {self.empleado.nombre_completo} ({self.fecha_retiro})"


class Auditoria(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name="auditorias")
    accion = models.CharField(max_length=200)
    tabla_afectada = models.CharField(max_length=100)
    registro_id = models.IntegerField()
    fecha = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "Auditoría"
        verbose_name_plural = "Auditoría"

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y %H:%M} {self.usuario} - {self.accion}"
