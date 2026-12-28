import os

from django.core.asgi import get_asgi_application
from django.core.exceptions import ImproperlyConfigured

# Sin valor por defecto: `local` significa SQLite y cookies sin `Secure` (encargo 34, hallazgo 15).
if not os.environ.get("DJANGO_SETTINGS_MODULE"):
    raise ImproperlyConfigured("DJANGO_SETTINGS_MODULE es obligatoria para el servidor ASGI")
application = get_asgi_application()
