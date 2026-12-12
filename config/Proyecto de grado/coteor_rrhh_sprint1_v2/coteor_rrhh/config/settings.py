"""Settings - Sistema RRHH COTEOR R.L."""
import os
from decimal import Decimal
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv opcional
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-inseguro-cambiar-en-produccion")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rrhh.apps.RrhhConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "rrhh.middleware.AuditoriaMiddleware",  # guarda request actual para la auditoría
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",  # expone `perms`
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------- Base de datos
if os.environ.get("DB_ENGINE") == "sqlite":  # solo para pruebas rápidas
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("DB_NAME", "coteor_rrhh"),
            "USER": os.environ.get("DB_USER", "root"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es"
FORMAT_MODULE_PATH = ["config.formats"]   # 3.928,05 (punto de miles, coma decimal)
TIME_ZONE = "America/La_Paz"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- Auth
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

# ---------------------------------------------------------------- Constantes de negocio (Bolivia)
SALARIO_MINIMO_NACIONAL = Decimal("2500.00")   # Bs - actualizar cada gestión
# Feriados nacionales trabajados se pagan x3. Lista de fechas "AAAA-MM-DD" (vacía = no se calcula).
# Ejemplo: FERIADOS = ["2026-11-02", "2026-12-25"]
FERIADOS = []
INDEMNIZACION_PROPORCIONAL = True   # True: 1 sueldo por año + fracción; False: solo años completos
RECIBO_PDF_ENGINE = "auto"          # "auto" (WeasyPrint si está disponible, si no ReportLab) | "weasyprint" | "reportlab"
PRIMA_PORCENTAJE_SUELDO = Decimal("25")        # la Prima equivale al 25% del sueldo (proporcional a los días)
# Datos de la empresa para los reportes oficiales (déjalos vacíos si no aplican)
EMPRESA_NIT = "1023503021"
EMPRESA_NRO_PATRONAL = ""          # N° de empleador (CNS / Ministerio de Trabajo)
NACIONALIDAD_POR_DEFECTO = "BOLIVIANA"   # el modelo Empleado no guarda nacionalidad
DIAS_ALERTA_CONTRATO = 30                      # contratos "POR VENCER" (dashboard y módulo Contratos)
# Bono de antigüedad = SMN * 3 * % de la escala (DS 21137)
BONO_ANTIGUEDAD_MULTIPLO_SMN = Decimal("3")   # DS 21137: 3 SMN
