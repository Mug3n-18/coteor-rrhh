"""
Fórmulas de planilla Bolivia. TODA la lógica de cálculo vive aquí (no en views).

NOTA sobre Bono de Antigüedad: según el DS 21137 se calcula sobre 3 salarios
mínimos nacionales (settings.BONO_ANTIGUEDAD_MULTIPLO_SMN = 3).
"""
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings

D = Decimal
CERO = D("0.00")

# Tasas laborales (sobre Total Ganado)
JUBILACION = D("0.10")
RIESGO_COMUN = D("0.0171")
COMISION_AFP = D("0.005")
APORTE_SOLIDARIO = D("0.005")
TASA_RC_IVA = D("0.13")
IMPUESTO_PRIMA = D("0.13")
DIAS_COMERCIALES = D("360")

# Aportes patronales (reporte)
PATRONAL_CNS = D("0.10")
PATRONAL_RIESGO = D("0.0171")
PATRONAL_SOLIDARIO = D("0.03")
PATRONAL_PROVIVIENDA = D("0.02")

# (años mínimos, porcentaje) de mayor a menor
ESCALA_ANTIGUEDAD = [
    (25, D("0.50")), (20, D("0.42")), (15, D("0.34")), (11, D("0.26")),
    (8, D("0.18")), (5, D("0.11")), (3, D("0.05")), (0, D("0.00")),
]


def q(valor):
    return D(valor).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def smn():
    return D(settings.SALARIO_MINIMO_NACIONAL)


def porcentaje_antiguedad(anios):
    for minimo, pct in ESCALA_ANTIGUEDAD:
        if anios >= minimo:
            return pct
    return D("0.00")


def bono_antiguedad(anios):
    return q(smn() * D(settings.BONO_ANTIGUEDAD_MULTIPLO_SMN) * porcentaje_antiguedad(anios))


def calcular_rc_iva(total_ganado):
    base = D(total_ganado) - 2 * smn()
    return q(base * TASA_RC_IVA) if base > 0 else CERO


def calcular_planilla_empleado(haber_basico, anios_antiguedad, horas_extras=CERO,
                               recargo_nocturno=CERO, horas_extras_domingo=CERO,
                               domingos_trabajados=CERO, descuento_sin_goce=CERO):
    """Devuelve un dict con los campos de PlanillaDetalle (sin FKs)."""
    haber_basico = q(haber_basico)
    bono = bono_antiguedad(anios_antiguedad)
    horas_extras, recargo_nocturno = q(horas_extras), q(recargo_nocturno)
    horas_extras_domingo, domingos_trabajados = q(horas_extras_domingo), q(domingos_trabajados)

    descuento_sin_goce = q(descuento_sin_goce)
    # Total Ganado = lo realmente devengado: se resta el descuento por permisos sin goce,
    # así los aportes de ley se calculan sobre lo efectivamente ganado.
    total = q(haber_basico + bono + horas_extras + recargo_nocturno
              + horas_extras_domingo + domingos_trabajados - descuento_sin_goce)
    jub, riesgo = q(total * JUBILACION), q(total * RIESGO_COMUN)
    com, sol = q(total * COMISION_AFP), q(total * APORTE_SOLIDARIO)
    rc_iva = calcular_rc_iva(total)
    liquido = q(total - (jub + riesgo + com + sol + rc_iva))
    return {
        "haber_basico": haber_basico, "bono_antiguedad": bono,
        "horas_extras": horas_extras, "recargo_nocturno": recargo_nocturno,
        "horas_extras_domingo": horas_extras_domingo, "domingos_trabajados": domingos_trabajados,
        "descuento_sin_goce": descuento_sin_goce, "total_ganado": total, "jubilacion_10": jub, "riesgo_comun_171": riesgo,
        "comision_afp_05": com, "aporte_solidario_05": sol, "rc_iva": rc_iva,
        "liquido_pagable": liquido,
    }


def aportes_patronales(total_ganado):
    t = D(total_ganado)
    partes = {
        "cns_10": q(t * PATRONAL_CNS), "riesgo_171": q(t * PATRONAL_RIESGO),
        "solidario_3": q(t * PATRONAL_SOLIDARIO), "provivienda_2": q(t * PATRONAL_PROVIVIENDA),
    }
    partes["total"] = q(sum(partes.values()))
    return partes


def calcular_aguinaldo(ultimo_sueldo, dias_trabajados):
    return q(D(ultimo_sueldo) / DIAS_COMERCIALES * D(dias_trabajados))


def calcular_prima(ultimo_sueldo, dias_trabajados, porcentaje_utilidad):
    """
    Prima = (Sueldo/360*días) * 25% * (%utilidad/100)  -  impuesto 13%.
    El 25% es settings.PRIMA_PORCENTAJE_SUELDO. `porcentaje_utilidad` es la parte de ese 25% que se
    reconoce (100 = prima completa, 50 = la mitad, 0 = sin prima).
    Ej.: 3.500, 360 días, 100 -> bruto 875,00; impuesto 113,75; líquido 761,25.
    """
    base = D(ultimo_sueldo) / DIAS_COMERCIALES * D(dias_trabajados)
    bruto = q(base * D(settings.PRIMA_PORCENTAJE_SUELDO) / 100 * D(porcentaje_utilidad) / 100)
    impuesto = q(bruto * IMPUESTO_PRIMA)
    return {"monto_bruto": bruto, "impuesto_13": impuesto, "liquido_pagable": q(bruto - impuesto)}


# =====================================================================
# SPRINT 2 - Asistencia y Permisos
# =====================================================================
from datetime import date, datetime, time, timedelta  # noqa: E402

HORAS_SEMANALES = D("48")
NOCHE_INICIO = time(20, 0)   # recargo nocturno: 20:00 a 06:00
NOCHE_DURACION = timedelta(hours=10)
DIAS_MES_COMERCIAL = D("30")


def _intervalo(fecha, ingreso, salida):
    """(inicio, fin) del turno; si la salida es <= ingreso, cruza la medianoche."""
    ini = datetime.combine(fecha, ingreso)
    fin = datetime.combine(fecha, salida)
    if fin <= ini:
        fin += timedelta(days=1)
    return ini, fin


def _horas(segundos):
    return q(D(segundos) / D(3600))


def calcular_hrs_trab(fecha, ingreso, salida):
    ini, fin = _intervalo(fecha, ingreso, salida)
    return _horas((fin - ini).total_seconds())


def calcular_hrs_nocturnas(fecha, ingreso, salida):
    """Horas del turno que caen entre las 20:00 y las 06:00."""
    ini, fin = _intervalo(fecha, ingreso, salida)
    segundos = 0
    for offset in (-1, 0, 1):  # ventanas nocturnas que empiezan el día anterior, el mismo día o el siguiente
        w_ini = datetime.combine(fecha + timedelta(days=offset), NOCHE_INICIO)
        inicio, fin_ov = max(ini, w_ini), min(fin, w_ini + NOCHE_DURACION)
        if fin_ov > inicio:
            segundos += (fin_ov - inicio).total_seconds()
    return _horas(segundos)


def aplicar_calculos(asistencia):
    """Rellena hrs_trab y hrs_nocturnas. hrs_ext la fija recalcular_hrs_ext_semana()."""
    asistencia.hrs_trab = calcular_hrs_trab(asistencia.fecha, asistencia.hora_ingreso, asistencia.hora_salida)
    asistencia.hrs_nocturnas = calcular_hrs_nocturnas(asistencia.fecha, asistencia.hora_ingreso, asistencia.hora_salida)
    asistencia.hrs_ext = CERO
    return asistencia


def inicio_semana(fecha):
    """Lunes de la semana de `fecha`."""
    return fecha - timedelta(days=fecha.weekday())


def recalcular_hrs_ext_semana(empleado, fecha):
    """
    Horas extra = horas trabajadas que exceden las 48 h de la semana (lunes a domingo).
    Se recalcula TODA la semana en orden cronológico, así no importa el orden de registro.
    `hrs_trab` incluye las extras (ordinarias = hrs_trab - hrs_ext).
    """
    from .models import Asistencia

    lunes = inicio_semana(fecha)
    acumulado = CERO
    for a in Asistencia.objects.filter(empleado=empleado, fecha__range=(lunes, lunes + timedelta(days=6))).order_by("fecha"):
        previo, acumulado = acumulado, acumulado + a.hrs_trab
        ext = q(max(acumulado - HORAS_SEMANALES, CERO) - max(previo - HORAS_SEMANALES, CERO))
        if a.hrs_ext != ext:
            Asistencia.objects.filter(pk=a.pk).update(hrs_ext=ext)  # update(): sin signals, sin ruido en auditoría


def calcular_dias_permiso(fecha_inicio, fecha_fin):
    return (fecha_fin - fecha_inicio).days + 1


def dias_sin_goce_en_mes(empleado, mes, anio):
    """Días de permisos APROBADOS con con_goce=False que caen dentro del mes (tope 30)."""
    from .models import Permiso

    primero = date(anio, mes, 1)
    ultimo = date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)
    total = 0
    for p in Permiso.objects.filter(empleado=empleado, estado="Aprobado", con_goce=False,
                                    fecha_inicio__lte=ultimo, fecha_fin__gte=primero):
        total += (min(p.fecha_fin, ultimo) - max(p.fecha_inicio, primero)).days + 1
    return min(total, int(DIAS_MES_COMERCIAL))


def descuento_sin_goce(sueldo_basico, dias):
    """Descuento en planilla (Sprint 3) = sueldo / 30 * días sin goce."""
    return q(D(sueldo_basico) / DIAS_MES_COMERCIAL * D(dias))


# =====================================================================
# SPRINT 3 - Planilla, Aguinaldo/Prima, Finiquito
# =====================================================================
from django.db import IntegrityError, transaction  # noqa: E402

from .utils import MESES_ES, anios_completos, dias_comerciales, ultimo_dia_mes  # noqa: E402

DIVISOR_HORA = D("240")        # valor hora = sueldo_basico / 240
FACTOR_HORA_EXTRA = D("2")     # hora extra = valor hora * 2
FACTOR_NOCTURNO = D("0.25")    # recargo nocturno = valor hora * 0.25


class PlanillaError(Exception):
    """Error de negocio al generar una planilla."""


def feriados():
    return {date.fromisoformat(f) for f in getattr(settings, "FERIADOS", [])}


def variables_asistencia_mes(mes, anio, empleado_ids):
    """
    Por empleado: horas extra, horas nocturnas, domingos trabajados y feriados trabajados del mes.
    Un feriado trabajado (aunque caiga en domingo) cuenta como feriado (x3); si no, domingo (x2).
    """
    from django.db.models import Sum

    from .models import Asistencia

    primero, ultimo = date(anio, mes, 1), ultimo_dia_mes(mes, anio)
    qs = Asistencia.objects.filter(fecha__range=(primero, ultimo), empleado_id__in=empleado_ids)
    out = {i: {"ext": CERO, "noc": CERO, "domingos": 0, "feriados": 0} for i in empleado_ids}
    for r in qs.values("empleado_id").annotate(ext=Sum("hrs_ext"), noc=Sum("hrs_nocturnas")):
        out[r["empleado_id"]].update(ext=r["ext"] or CERO, noc=r["noc"] or CERO)
    fer = feriados()
    for emp_id, fecha in qs.values_list("empleado_id", "fecha"):
        if fecha in fer:
            out[emp_id]["feriados"] += 1
        elif fecha.weekday() == 6:
            out[emp_id]["domingos"] += 1
    return out


def calcular_detalle_empleado(empleado, mes, anio, var):
    """Calcula todos los campos de PlanillaDetalle para un empleado y un mes."""
    sueldo = D(empleado.sueldo_basico)
    anios = anios_completos(empleado.fecha_ingreso, ultimo_dia_mes(mes, anio))

    # Horas extras = hrs_ext del mes * (sueldo / 240 * 2).  (fórmula simple acordada; se multiplica
    # primero y se divide al final para no acumular error de redondeo)
    horas_extras = q(D(var["ext"]) * sueldo * FACTOR_HORA_EXTRA / DIVISOR_HORA)
    # Recargo nocturno = hrs_nocturnas * (sueldo / 240 * 0.25)
    recargo = q(D(var["noc"]) * sueldo * FACTOR_NOCTURNO / DIVISOR_HORA)
    # Domingos trabajados (dominical x2) = sueldo / 30 * 2 por cada domingo con asistencia
    domingos = q(var["domingos"] * sueldo * 2 / DIAS_MES_COMERCIAL)
    # Feriados trabajados (dominical x3) = sueldo / 30 * 3 por cada feriado con asistencia.
    # Solo se calcula si settings.FERIADOS tiene fechas; sin datos queda en 0.
    feriados_x3 = q(var["feriados"] * sueldo * 3 / DIAS_MES_COMERCIAL)

    dias_sg = dias_sin_goce_en_mes(empleado, mes, anio)       # Sprint 2
    desc_sg = descuento_sin_goce(sueldo, dias_sg)             # sueldo / 30 * días

    datos = calcular_planilla_empleado(
        sueldo, anios, horas_extras=horas_extras, recargo_nocturno=recargo,
        horas_extras_domingo=feriados_x3, domingos_trabajados=domingos, descuento_sin_goce=desc_sg)
    datos["dias_sin_goce"] = dias_sg
    return datos


@transaction.atomic
def generar_planilla(mes, anio, tipo, usuario):
    """Crea Planilla + PlanillaDetalle para los empleados ACTIVOS del tipo indicado."""
    from .models import Empleado, Planilla, PlanillaDetalle

    if Planilla.objects.filter(mes=mes, anio=anio, tipo=tipo).exists():
        raise PlanillaError(f"Ya existe planilla de {MESES_ES[mes]} {anio} ({tipo}).")
    empleados = list(Empleado.objects.filter(
        estado="ACTIVO", tipo_personal=tipo, fecha_ingreso__lte=ultimo_dia_mes(mes, anio)))
    if not empleados:
        raise PlanillaError(f"No hay empleados ACTIVOS de personal {tipo} para {MESES_ES[mes]} {anio}.")

    variables = variables_asistencia_mes(mes, anio, [e.pk for e in empleados])
    detalles = [PlanillaDetalle(empleado=e, **calcular_detalle_empleado(e, mes, anio, variables[e.pk]))
                for e in empleados]

    planilla = Planilla(
        mes=mes, anio=anio, tipo=tipo, generado_por=usuario,
        total_ganado=sum((d.total_ganado for d in detalles), CERO),
        total_descuentos=sum((d.jubilacion_10 + d.riesgo_comun_171 + d.comision_afp_05
                              + d.aporte_solidario_05 + d.rc_iva for d in detalles), CERO),
        liquido_pagable=sum((d.liquido_pagable for d in detalles), CERO))
    planilla._audit_accion = "Generó planilla"
    try:
        planilla.save()
    except IntegrityError:
        raise PlanillaError(f"Ya existe planilla de {MESES_ES[mes]} {anio} ({tipo}).")
    for d in detalles:
        d.planilla = planilla
    PlanillaDetalle.objects.bulk_create(detalles)  # bulk: una sola fila de auditoría por planilla
    return planilla


def calcular_aguinaldo_prima(empleado, gestion, tipo, porcentaje_utilidad=None, dias=None, sueldo=None):
    """Campos de AguinaldoPrima. Último sueldo = sueldo_basico actual del empleado."""
    inicio, fin = max(empleado.fecha_ingreso, date(gestion, 1, 1)), date(gestion, 12, 31)
    if inicio > fin:
        raise ValueError("El empleado aún no había ingresado en esa gestión.")
    dias = min(int(dias), 360) if dias else dias_comerciales(inicio, fin)
    sueldo = q(sueldo if sueldo is not None else empleado.sueldo_basico)
    if tipo == "Aguinaldo":   # el impuesto 13% va SOLO en la Prima
        bruto = calcular_aguinaldo(sueldo, dias)
        return {"ultimo_sueldo": sueldo, "dias_trabajados": dias, "monto_bruto": bruto,
                "impuesto_13": CERO, "liquido_pagable": bruto, "porcentaje_utilidad": None}
    prima = calcular_prima(sueldo, dias, porcentaje_utilidad)
    return {"ultimo_sueldo": sueldo, "dias_trabajados": dias, "porcentaje_utilidad": q(porcentaje_utilidad), **prima}


def calcular_finiquito(empleado, fecha_retiro, porcentaje_utilidad=100):
    """
    aguinaldo proporcional = sueldo/360 * días de la gestión del retiro
    prima proporcional     = (idem) * %utilidad - 13%   (líquido)
    indemnización          = 1 sueldo por año trabajado (con fracción si INDEMNIZACION_PROPORCIONAL)
    """
    sueldo = q(empleado.sueldo_basico)
    dias_gestion = dias_comerciales(max(empleado.fecha_ingreso, date(fecha_retiro.year, 1, 1)), fecha_retiro)
    aguinaldo = calcular_aguinaldo(sueldo, dias_gestion)
    prima = calcular_prima(sueldo, dias_gestion, porcentaje_utilidad)["liquido_pagable"]
    dias_total = dias_comerciales(empleado.fecha_ingreso, fecha_retiro)
    if settings.INDEMNIZACION_PROPORCIONAL:
        indemnizacion, anios = q(sueldo * D(dias_total) / DIAS_COMERCIALES), q(D(dias_total) / DIAS_COMERCIALES)
    else:
        anios = D(dias_total // 360)
        indemnizacion = q(sueldo * anios)
    return {"aguinaldo_proporcional": aguinaldo, "prima_proporcional": prima, "indemnizacion": indemnizacion,
            "total_pagar": q(aguinaldo + prima + indemnizacion), "anios_trabajados": anios, "dias_gestion": dias_gestion}
