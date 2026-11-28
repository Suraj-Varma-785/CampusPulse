"""
Django settings for CampusPulse project.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    # Generate a temporary secret key for development and warn.
    from django.utils.crypto import get_random_string
    SECRET_KEY = get_random_string(50)
    print('Warning: DJANGO_SECRET_KEY not set; using temporary development secret key.')
    # If explicitly running in production mode (DJANGO_DEBUG=False), abort.
    if os.getenv('DJANGO_DEBUG', 'True') != 'True':
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set in production environments.')

DEBUG = os.getenv('DJANGO_DEBUG', 'True') == 'True'

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'campuspulse_app.apps.CampuspulseAppConfig',
    'dehv.apps.DehvConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'campuspulse_app.middleware.CsrfHeaderMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'campuspulse_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'campuspulse_app.context_processors.app_globals',
            ],
        },
    },
]

WSGI_APPLICATION = 'campuspulse_project.wsgi.application'

# Database Configuration
# Uses SQLite by default for zero-config out-of-the-box reliability.
# Supports MySQL (e.g. XAMPP) if USE_MYSQL=1 is set.
USE_MYSQL = os.environ.get('USE_MYSQL', '0') == '1'

if USE_MYSQL:
    import pymysql
    pymysql.install_as_MySQLdb()

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('CP_DB_NAME', 'campuspulse'),
            'USER': os.environ.get('CP_DB_USER', 'root'),
            'PASSWORD': os.environ.get('CP_DB_PASS', ''),
            'HOST': os.environ.get('CP_DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('CP_DB_PORT', '3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_USER_MODEL = 'campuspulse_app.User'

AUTHENTICATION_BACKENDS = [
    'campuspulse_app.backends.EmailOrUsernameModelBackend',
    'django.contrib.auth.backends.ModelBackend',
]

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 6},
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = False

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/assets/'
STATICFILES_DIRS = [
    BASE_DIR / 'public' / 'assets',
]

# Media files (Uploaded covers, photos)
MEDIA_URL = '/uploads/'
MEDIA_ROOT = BASE_DIR / 'public' / 'uploads'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CSRF_TRUSTED_ORIGINS = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'http://localhost:8080',
    'http://127.0.0.1:8080',
]

# AI API Keys (OpenRouter & Google Gemini; set in .env)
OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY', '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')
OPENROUTER_MODEL = os.environ.get('OPENROUTER_MODEL', 'google/gemini-2.0-flash-001')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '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')
GEMINI_API_KEY_BACKUP = os.environ.get('GEMINI_API_KEY_BACKUP', '')
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-1.5-flash')

# Attendance Security
QR_ROTATION_SECONDS = 10
QR_GRACE_WINDOWS = 1
MANUAL_ATTEMPTS_LIMIT = 5
MANUAL_ATTEMPTS_DECAY = 60
MAX_UPLOAD_SIZE = 5 * 1024 * 1024
