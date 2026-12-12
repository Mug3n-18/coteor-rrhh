"""Auditoría automática: quién creó / modificó / eliminó qué."""
from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .middleware import get_current_request
from .models import AguinaldoPrima, Asistencia, Auditoria, Empleado, Finiquito, Permiso, Planilla, PlanillaDetalle
from .utils import get_client_ip

AUDITADOS = (Empleado, Asistencia, Permiso, Planilla, PlanillaDetalle, AguinaldoPrima, Finiquito)


def _registrar(usuario, accion, tabla, registro_id, request=None):
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return  # acciones del sistema (migraciones, comandos) no se auditan
    Auditoria.objects.create(usuario=usuario, accion=accion[:200], tabla_afectada=tabla,
                             registro_id=registro_id or 0, ip=get_client_ip(request))


def _guardado(sender, instance, created, **kwargs):
    request = get_current_request()
    if request is None:
        return
    accion = getattr(instance, "_audit_accion", None) or ("Creó" if created else "Modificó")
    _registrar(request.user, f"{accion}: {instance}", sender._meta.model_name, instance.pk, request)


def _eliminado(sender, instance, **kwargs):
    request = get_current_request()
    if request is None:
        return
    accion = getattr(instance, "_audit_accion", None) or "Eliminó"
    _registrar(request.user, f"{accion}: {instance}", sender._meta.model_name, instance.pk, request)


for _m in AUDITADOS:
    post_save.connect(_guardado, sender=_m, dispatch_uid=f"audit_save_{_m.__name__}")
    post_delete.connect(_eliminado, sender=_m, dispatch_uid=f"audit_del_{_m.__name__}")


@receiver(user_logged_in)
def _login(sender, request, user, **kwargs):
    _registrar(user, "Inició sesión", "user", user.pk, request)


def registrar_accion(request, accion, tabla, registro_id=0):
    """Registro manual en Auditoría (descargas de reportes, etc.)."""
    _registrar(request.user, accion, tabla, registro_id, request)


@receiver(user_logged_out)
def _logout(sender, request, user, **kwargs):
    _registrar(user, "Cerró sesión", "user", getattr(user, "pk", 0), request)


@receiver(user_login_failed)
def _login_fallido(sender, credentials, request=None, **kwargs):
    usuario = User.objects.filter(username=credentials.get("username", "")).first()
    if usuario:  # solo si el usuario existe (la tabla exige un usuario)
        _registrar(usuario, "Intento de inicio de sesión fallido", "user", usuario.pk, request)
