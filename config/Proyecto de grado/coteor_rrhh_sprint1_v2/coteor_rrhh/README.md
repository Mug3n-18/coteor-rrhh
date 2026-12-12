# Sistema de Gestión de RRHH - COTEOR R.L.

Django 4.2 · Python 3.11 · MySQL 8 (utf8mb4) · Bootstrap 5 · HTMX

## Instalación
```bash
python -m venv venv && source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt                       # Windows: requirements-windows.txt
cp .env.example .env                                  # edita las credenciales de MySQL
mysql -u root -p -e "CREATE DATABASE coteor_rrhh CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
python manage.py migrate
python manage.py setup_inicial                        # grupos Admin/Gerente/Empleado + usuario admin / admin123
python manage.py runserver
```
Entra con `admin / admin123` y cambia la contraseña (icono de llave, arriba a la derecha).

## Roles
| Rol | Puede |
|---|---|
| Admin | Todo (la baja de empleados es lógica: nunca se borran) |
| Gerente | Ver dashboard, empleados (CI y dirección ocultas), asistencia, planillas y reportes (CI oculta) |
| Empleado | Ver su propia asistencia y su propio recibo |

## Módulos
Empleados · Asistencia · Permisos · Contratos · Planilla · Recibo PDF · Aguinaldo y Prima · Finiquito ·
Reportes OVT / AFP / CNS (Excel) · Auditoría (filtros y exportación a Excel).

## Recibos PDF en Windows
WeasyPrint necesita GTK3 (https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows).
Si no está, se usa **ReportLab** automáticamente. Para forzar un motor: `RECIBO_PDF_ENGINE` en `config/settings.py`.

## Configuración de negocio (`config/settings.py`)
`SALARIO_MINIMO_NACIONAL`, `BONO_ANTIGUEDAD_MULTIPLO_SMN` (3), `PRIMA_PORCENTAJE_SUELDO` (25), `FERIADOS`,
`INDEMNIZACION_PROPORCIONAL`, `EMPRESA_NIT`, `EMPRESA_NRO_PATRONAL`, `NACIONALIDAD_POR_DEFECTO`.

## Antes de producción
`DJANGO_DEBUG=0`, una `DJANGO_SECRET_KEY` propia y larga, `DJANGO_ALLOWED_HOSTS` con tu dominio/IP, HTTPS, y respaldos de la base de datos.
