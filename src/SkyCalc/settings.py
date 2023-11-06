from importlib.util import find_spec
from pathlib import Path

from django.conf.locale.en import formats as en_formats


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent
TESTS_DIR = BASE_DIR


# SECURITY WARNING: Keep the secret key used in production secret!
SECRET_KEY = "django-insecure-s52r086bt*@qv@op_6=b#4aj36zieyo=8pb%5*s7f$!v99v&&2"

# SECURITY WARNING: Don't run with debug turned on in production!
DEBUG = True

# SECURITY WARNING: These must be changed in production!
ALLOWED_HOSTS = ['*']
INTERNAL_IPS = ['127.0.0.1']

# Whether to enforce HTTP Strict Transport Security
# (see https://docs.djangoproject.com/en/stable/ref/middleware/#http-strict-transport-security);
# the value of this determines whether to set some HSTS settings below
# SECURITY WARNING: This should be set to `True` in production!
ENFORCE_HSTS = False  # (Custom setting)

# The `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` and `LANGUAGE_COOKIE_SECURE` will be set to this value
# SECURITY WARNING: This should be set to `True` in production!
COOKIE_SECURE = False  # (Custom setting)

DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 2 ** 20  # 5 MiB (should be enough for the various API responses)
FILE_MAX_SIZE = 25 * 2 ** 20  # 25 MiB (Custom setting)

# Set local settings
try:
    from .local_settings import *
except ImportError:
    pass


if ENFORCE_HSTS:
    SECURE_HSTS_SECONDS = 63072000  # 2 years
    # SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True  # See https://hstspreload.org/

# Whether browsers may ensure that the session cookie is only sent under an HTTPS connection
SESSION_COOKIE_SECURE = COOKIE_SECURE
# Whether browsers may ensure that the CSRF cookie is only sent under an HTTPS connection
CSRF_COOKIE_SECURE = COOKIE_SECURE
# Whether browsers may ensure that the language cookie is only sent under an HTTPS connection
LANGUAGE_COOKIE_SECURE = COOKIE_SECURE


# The call to `find_spec()` returns something other than `None` only if `django-debug-toolbar` is installed
USE_DEBUG_TOOLBAR = DEBUG and find_spec('debug_toolbar') is not None  # (Custom setting)

# Application definition

INSTALLED_APPS = [
    # App used for things regarding the whole project or across other apps
    # (Should be listed first, to be able to override things like management commands)
    'SkyCalc.apps.SkyCalcConfig',

    # Built-in Django apps
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party packages
    'simple_history',

    # Project apps, listed alphabetically
    'calc',
    'item',
    'minion',
    'user',

    'util',

    # Contains a lot of useful management commands, but is not strictly necessary for the project.
    # See this page for a list of all management commands:
    # https://django-extensions.readthedocs.io/en/latest/command_extensions.html
    'django_extensions',

    *(['debug_toolbar'] if USE_DEBUG_TOOLBAR else []),

    # Should be placed last, "to ensure that exceptions inside other apps' signal handlers do not affect the integrity
    # of file deletions within transactions" (from https://github.com/un1t/django-cleanup/tree/8.0.0#configuration)
    # 'django_cleanup.apps.CleanupConfig',
]

MIDDLEWARE = [
    *(['debug_toolbar.middleware.DebugToolbarMiddleware'] if USE_DEBUG_TOOLBAR else []),

    # (See hints for ordering at https://docs.djangoproject.com/en/stable/ref/middleware/#middleware-ordering)
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',

    'simple_history.middleware.HistoryRequestMiddleware',
]

ROOT_URLCONF = 'SkyCalc.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',

                'SkyCalc.context_processors.common_context_variables',
            ],
        },
    },
]
# TODO: should be removed when upgrading to Django 5.0 (see https://docs.djangoproject.com/en/4.1/releases/4.1/#forms)
FORM_RENDERER = 'django.forms.renderers.DjangoDivFormRenderer'

WSGI_APPLICATION = 'SkyCalc.wsgi.application'


# Database
# https://docs.djangoproject.com/en/stable/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': REPO_DIR / 'db.sqlite3',
        'TEST': {
            'MIRROR': 'default',
        },
    },
}


# Storage
# https://docs.djangoproject.com/en/stable/ref/settings/#std-setting-STORAGES
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        # This is based on Django's ManifestStaticFilesStorage, which appends every static file's MD5 hash to its
        # filename, which avoids waiting for browsers' cache to update if a file's contents change
        'BACKEND': 'SkyCalc.staticfiles.ManifestStaticFilesStorage',
    },
}


# Password validation
# https://docs.djangoproject.com/en/stable/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

AUTH_USER_MODEL = 'user.User'


# Internationalization
# https://docs.djangoproject.com/en/stable/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True

# Set 24-hour time format for English
for format_name in ('TIME_FORMAT', 'DATETIME_FORMAT', 'SHORT_DATETIME_FORMAT'):
    format_str: str = getattr(en_formats, format_name)
    setattr(en_formats, format_name, format_str.replace('P', 'H:i'))

en_formats.THOUSAND_SEPARATOR = " "


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/stable/howto/static-files/

STATIC_ROOT = REPO_DIR.parent / 'static'
STATIC_URL = 'static/'

# User-uploaded files
# https://docs.djangoproject.com/en/stable/howto/static-files/#serving-files-uploaded-by-a-user-during-development

MEDIA_ROOT = REPO_DIR.parent / 'media'
MEDIA_URL = '/media/'

# Default primary key field type
# https://docs.djangoproject.com/en/stable/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# See https://django-simple-history.readthedocs.io/en/stable/historical_model.html#filefield-as-a-charfield
SIMPLE_HISTORY_FILEFIELD_TO_CHARFIELD = True


if USE_DEBUG_TOOLBAR:
    DEBUG_TOOLBAR_CONFIG = {
        'RENDER_PANELS': False,
        'DISABLE_PANELS': {
            # 'debug_toolbar.panels.history.HistoryPanel',
            'debug_toolbar.panels.versions.VersionsPanel',
            # 'debug_toolbar.panels.timer.TimerPanel',
            # 'debug_toolbar.panels.settings.SettingsPanel',
            # 'debug_toolbar.panels.headers.HeadersPanel',
            # 'debug_toolbar.panels.request.RequestPanel',
            'debug_toolbar.panels.sql.SQLPanel',
            'debug_toolbar.panels.staticfiles.StaticFilesPanel',
            'debug_toolbar.panels.templates.TemplatesPanel',
            'debug_toolbar.panels.cache.CachePanel',
            'debug_toolbar.panels.signals.SignalsPanel',
            'debug_toolbar.panels.redirects.RedirectsPanel',
            'debug_toolbar.panels.profiling.ProfilingPanel',
        },
    }


# See https://docs.djangoproject.com/en/stable/topics/logging/ for
# more details on how to customize your logging configuration.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': "{message}",
            'style': '{',
        },
        'verbose': {
            'format': "{levelname}\t| {name}\t|\t{message}",
            'style': '{',
        },
    },
    'filters': {
        'require_debug_false': {
            '()': 'django.utils.log.RequireDebugFalse',
        },
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
    },
    'handlers': {
        'mail_admins': {
            'level': 'ERROR',
            'filters': ['require_debug_false'],
            'class': 'django.utils.log.AdminEmailHandler',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': True,
        },
        'django.request': {
            'handlers': ['mail_admins'],
            'level': 'ERROR',
            'propagate': True,
        },
        **{
            f'django.{disabled_logger_name}': {'propagate': False}
            for disabled_logger_name in ['db', 'template', 'utils']
        },
    },
}

"""
Uncomment to print all database queries to the console;
useful for checking e.g. that a request doesn't query the database more times than necessary.
"""
# LOGGING['loggers']['django.db'] = {
#     'level': 'DEBUG',
#     'propagate': True,
# }
