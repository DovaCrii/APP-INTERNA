import os

from django.core.asgi import get_asgi_application

os.environ["DJANGO_SETTINGS_MODULE"] = "s1b_app.settings"  # pixi fija el de server/
application = get_asgi_application()

if os.environ.get("S1B_ANCLA") == "1" and os.environ.get("S1B_DB", "sqlite") == "sqlite":
    # Hipótesis S1b: una conexión SQLite abierta de forma permanente evita que cada cierre de la
    # última conexión haga checkpoint/borrado del WAL y que cada apertura lo recupere.
    import sqlite3

    from django.conf import settings

    _ANCLA = sqlite3.connect(settings.DATABASES["default"]["NAME"])
    _ANCLA.execute("PRAGMA journal_mode=WAL")
    _ANCLA.execute("SELECT count(*) FROM sqlite_master").fetchall()
