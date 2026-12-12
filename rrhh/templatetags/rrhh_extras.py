from django import template

register = template.Library()


@register.filter
def ocultar(valor, perms):
    """{{ e.cedula|ocultar:perms }} -> '***' si no tiene permiso ver_datos_sensibles."""
    if perms["rrhh"]["ver_datos_sensibles"]:
        return valor
    return "***"
