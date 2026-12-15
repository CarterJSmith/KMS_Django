"""
Django settings for core project.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Security ---
DEBUG = os.environ.get('DEBUG', 'True').lower() in {'true', '1', 'yes', 'on'}
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('SECRET_KEY must be set when DEBUG is disabled.')
    SECRET_KEY = 'django-insecure-local-development-only'
elif not DEBUG and SECRET_KEY.startswith('django-insecure-'):
    raise ImproperlyConfigured('Use a production SECRET_KEY when DEBUG is disabled.')
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
    if host.strip()
]
if not DEBUG and ALLOWED_HOSTS == ['localhost', '127.0.0.1']:
    raise ImproperlyConfigured('Set ALLOWED_HOSTS for the production hostname.')
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
SECURE_COOKIES = os.environ.get(
    'SECURE_COOKIES', 'False' if DEBUG else 'True'
).lower() in {'true', '1', 'yes', 'on'}
SESSION_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_SECURE = SECURE_COOKIES

# --- Applications ---
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'buildings',
    'Resident',
    'orders',
    'menus',
    'axes',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.auth.middleware.LoginRequiredMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # AxesMiddleware must be last so it can observe the result of authentication.
    'axes.middleware.AxesMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'orders.context_processors.unread_notification_count',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'

# --- Database ---
# DB_HOST selects PostgreSQL; production SQLite requires explicit opt-in.
DB_HOST = os.environ.get('DB_HOST')
USE_EPHEMERAL_SQLITE = (
    os.environ.get('USE_EPHEMERAL_SQLITE', 'False').lower()
    in {'true', '1', 'yes', 'on'}
)
if DB_HOST:
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    if not DEBUG and (
        not DB_PASSWORD or DB_PASSWORD == 'local-only-postgres-password'
    ):
        raise ImproperlyConfigured('Set a production DB_PASSWORD when DEBUG is disabled.')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'kmsdb'),
            'USER': os.environ.get('DB_USER', 'kmsadmin'),
            'PASSWORD': DB_PASSWORD,
            'HOST': DB_HOST,
            'PORT': os.environ.get('DB_PORT', '5432'),
            'CONN_MAX_AGE': 60,
        }
    }
elif DEBUG or USE_EPHEMERAL_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    raise ImproperlyConfigured(
        'DB_HOST must be set when DEBUG is disabled unless '
        'USE_EPHEMERAL_SQLITE is enabled.'
    )

# --- Password validation ---
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- Internationalization ---
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'America/New_York'
USE_I18N = True
USE_TZ = True

# --- Static and Media Files ---
AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID', '')
AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY', '')
AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME', '')
AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME', 'us-east-1')
AWS_S3_CUSTOM_DOMAIN = f'{AWS_STORAGE_BUCKET_NAME}.s3.{AWS_S3_REGION_NAME}.amazonaws.com'
AWS_DEFAULT_ACL = None
AWS_QUERYSTRING_AUTH = False
AWS_S3_OBJECT_PARAMETERS = {'CacheControl': 'max-age=86400'}

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_ROOT = BASE_DIR / 'media'
MEDIA_URL = '/media/'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

if AWS_STORAGE_BUCKET_NAME:
    INSTALLED_APPS.append('storages')
    STORAGES['default'] = {
        'BACKEND': 'storages.backends.s3boto3.S3Boto3Storage',
        'OPTIONS': {'location': 'media'},
    }
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'

# --- Auth ---
AUTH_USER_MODEL = 'buildings.User'
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/login/'

# AxesStandaloneBackend must come first so lockouts are enforced before
# credentials are checked; ModelBackend still performs the actual auth.
AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]

# --- Login rate limiting / brute-force protection (django-axes) ---
# Records failed login attempts in the database (RDS in production), so the
# limit is shared across all gunicorn workers and survives restarts — no Redis
# or cache backend required.
AXES_FAILURE_LIMIT = 7              # lock after 7 failed attempts
AXES_COOLOFF_TIME = 1              # auto-unlock after 1 hour (integer = hours)
AXES_RESET_ON_SUCCESS = True       # a successful login clears the failure count
# Lock on the (username, IP) pair: stops brute-forcing a given account from a
# given host without letting an attacker lock real users out, and without
# punishing everyone sharing a NAT/office IP.
AXES_LOCKOUT_PARAMETERS = [['username', 'ip_address']]
# Behind nginx, Django's REMOTE_ADDR is 127.0.0.1, so the real client IP must be
# read from the X-Forwarded-For header. nginx is configured to OVERWRITE this
# header with the real connecting IP (not append), so the value is trustworthy
# and cannot be spoofed by the client. See DEPLOY.md Phase 7.2.
AXES_IPWARE_META_PRECEDENCE_ORDER = ['HTTP_X_FORWARDED_FOR', 'REMOTE_ADDR']
# Friendly branded lockout page instead of the default plain-text 429 response.
# Keep the "one hour" wording in this template in sync with AXES_COOLOFF_TIME above.
AXES_LOCKOUT_TEMPLATE = 'registration/lockout.html'

# --- Manager-created staff accounts ---
# Maximum number of cook/employee accounts managers may create (total, across
# all buildings). Override per environment with the env var of the same name.
MANAGER_CREATED_ACCOUNT_LIMIT = int(os.environ.get('MANAGER_CREATED_ACCOUNT_LIMIT', '20'))

# --- Production security headers (only active when DEBUG=False) ---
if not DEBUG:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    if os.environ.get('TRUST_X_FORWARDED_PROTO', '').lower() in {'true', '1', 'yes', 'on'}:
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
