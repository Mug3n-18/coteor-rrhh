"""Utilidades generales (fechas, IP)."""
from django.utils import timezone


def anios_completos(desde, hasta=None):
    """Años cumplidos entre dos fechas (sirve para edad y antigüedad)."""
    if not desde:
        return None
    hasta = hasta or timezone.localdate()
    return hasta.year - desde.year - ((hasta.month, hasta.day) < (desde.month, desde.day))


def calcular_edad(fecha_nac, hoy=None):
    return anios_completos(fecha_nac, hoy)


def get_client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


MESES_ES = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
            "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def ultimo_dia_mes(mes, anio):
    from datetime import date, timedelta
    return date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)


def _dia_360(f):
    """Día del mes bajo convención 30/360 (el último día de febrero cuenta como 30)."""
    if f.month == 2 and f == ultimo_dia_mes(2, f.year):
        return 30
    return min(f.day, 30)


def dias_comerciales(inicio, fin):
    """Días entre dos fechas (inclusive) con año comercial de 360 días. 1-ene a 31-dic = 360."""
    if fin < inicio:
        return 0
    return ((fin.year - inicio.year) * 360 + (fin.month - inicio.month) * 30
            + (_dia_360(fin) - _dia_360(inicio)) + 1)


_UNI = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
        "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno",
        "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_DEC = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_CEN = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos",
        6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def _menos_de_mil(n, apocope=False):
    if n == 100:
        return "cien"
    partes = []
    c, r = divmod(n, 100)
    if c:
        partes.append(_CEN[c])
    if r:
        if r < 30:
            palabra = _UNI[r]
            if apocope and r == 1:
                palabra = "un"
            elif apocope and r == 21:
                palabra = "veintiún"
            partes.append(palabra)
        else:
            d, u = divmod(r, 10)
            palabra = _DEC[d]
            if u:
                palabra += " y " + ("un" if apocope and u == 1 else _UNI[u])
            partes.append(palabra)
    return " ".join(partes)


def entero_a_letras(n):
    if n == 0:
        return "cero"
    millones, resto = divmod(n, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("un millón" if millones == 1 else _menos_de_mil(millones, True) + " millones")
    if miles:
        partes.append("mil" if miles == 1 else _menos_de_mil(miles, True) + " mil")
    if unidades:
        partes.append(_menos_de_mil(unidades))
    return " ".join(partes)


def monto_en_letras(valor):
    """3775.28 -> 'Tres mil setecientos setenta y cinco 28/100 Bolivianos'"""
    from decimal import ROUND_HALF_UP, Decimal
    centavos_total = int((Decimal(valor) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    enteros, centavos = divmod(abs(centavos_total), 100)
    return f"{entero_a_letras(enteros).capitalize()} {centavos:02d}/100 Bolivianos"
