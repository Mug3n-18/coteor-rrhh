from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand

GERENTE = ["view_empleado", "view_asistencia", "view_planilla", "view_planilladetalle",
           "ver_dashboard", "ver_reportes"]
EMPLEADO = ["ver_mi_recibo", "ver_mi_asistencia"]


class Command(BaseCommand):
    help = "Crea los grupos Admin/Gerente/Empleado y el usuario admin inicial."

    def handle(self, *args, **opts):
        perms = Permission.objects.filter(content_type__app_label="rrhh")

        admin_g, _ = Group.objects.get_or_create(name="Admin")
        # Admin: todo, excepto borrar empleados (solo baja lógica)
        admin_g.permissions.set(perms.exclude(codename="delete_empleado"))

        gerente_g, _ = Group.objects.get_or_create(name="Gerente")
        gerente_g.permissions.set(perms.filter(codename__in=GERENTE))

        empleado_g, _ = Group.objects.get_or_create(name="Empleado")
        empleado_g.permissions.set(perms.filter(codename__in=EMPLEADO))

        user, created = User.objects.get_or_create(
            username="admin",
            defaults={"is_staff": True, "is_superuser": True, "email": "admin@coteor.bo"},
        )
        if created:
            user.set_password("admin123")
            user.save()
        user.groups.add(admin_g)

        self.stdout.write(self.style.SUCCESS("Grupos listos."))
        if created:
            self.stdout.write(self.style.WARNING("Usuario admin / admin123 creado: cambia la contraseña."))
