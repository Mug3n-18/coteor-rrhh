from django.contrib.auth.mixins import UserPassesTestMixin


class GrupoRequeridoMixin(UserPassesTestMixin):
    """Permite el acceso solo a usuarios de ciertos Groups de Django."""
    grupos_permitidos = ()

    def test_func(self):
        u = self.request.user
        return u.is_authenticated and (
            u.is_superuser or u.groups.filter(name__in=self.grupos_permitidos).exists()
        )


def empleado_de_usuario(user):
    """Empleado vinculado al usuario (request.user.empleado) o None."""
    try:
        return user.empleado
    except Exception:  # RelatedObjectDoesNotExist / AnonymousUser
        return None
