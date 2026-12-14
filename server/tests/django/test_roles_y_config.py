"""Matriz única de roles, equivalencia con AeroBim y configuración de BD por entorno."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from accounts import roles
from accounts.models import Membership
from config.settings.db import construir_databases
from design import services as svc
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command

LOCAL = Path("/tmp/jej-local-fx")
PG = {
    "JEJ_DB_ENGINE": "postgresql",
    "JEJ_DB_NAME": "fx",
    "JEJ_DB_USER": "fx",
    "JEJ_DB_HOST": "localhost",
    "JEJ_DB_PASSWORD": "x-de-prueba",  # FIXTURE
    "JEJ_DB_SSLMODE": "verify-full",
    "JEJ_DB_POOL_MIN": "2",
    "JEJ_DB_POOL_MAX": "7",
}


def test_roles_coinciden_con_el_modelo_y_con_aerobim():
    assert set(roles.ROLES) == {r for r, _ in Membership.ROLES}
    cubiertos = set().union(*roles.PERFIL_AEROBIM.values())
    assert cubiertos == set(roles.ROLES)  # todo rol del modelo tiene un alias; ninguno queda fuera
    assert set(roles.PERFIL_AEROBIM) == {
        "Administrador",
        "Coordinador BIM",
        "Proyectista",
        "Revisor",
        "Mandante",
    }
    for acc, permitidos in roles.ACCIONES.items():
        assert permitidos <= set(roles.ROLES), acc


def test_mandante_no_tiene_ninguna_accion_y_administrar_es_solo_admin():
    assert not [a for a in roles.ACCIONES if roles.puede(roles.CLIENTE_OBSERVADOR, a)]
    assert roles.roles_con("administracion.membresias") == {roles.ADMIN}
    assert not roles.puede(None, "registro.ver")


def test_accion_desconocida_se_rechaza_no_se_permite():
    with pytest.raises(roles.AccionDesconocida):
        roles.puede(roles.ADMIN, "registro.inventada")


def test_diseno_usa_la_misma_matriz_y_conserva_su_politica():
    assert svc.PERMISOS == {
        "crear_editado": {"MODELADOR", "ESPECIALISTA", "COORDINADOR"},
        "crear_importado": {"MODELADOR", "ESPECIALISTA", "COORDINADOR", "TOPOGRAFO"},
        "revisar": {"REVISOR", "COORDINADOR", "DIRECCION"},
        "publicar": {"COORDINADOR", "DIRECCION", "REVISOR"},
    }
    for a, rs in svc.PERMISOS.items():
        assert rs == roles.roles_con(f"diseno.{a}")


def test_revisor_distinto_de_autor():
    assert roles.mismo_actor(3, 3) and not roles.mismo_actor(3, 4)
    assert not roles.mismo_actor(None, None)


def test_ningun_otro_modulo_define_conjuntos_de_roles():
    """Una sola matriz: fuera de accounts/roles.py no se redefinen conjuntos de códigos de rol."""
    raiz = Path(__file__).resolve().parents[2]
    codigos = set(roles.ROLES)
    sospechosos = []
    for ruta in (
        raiz / "design" / "services.py",
        raiz / "registro" / "servicios.py",
        raiz / "registro" / "api.py",
        raiz / "seguimiento" / "servicios.py",
        raiz / "seguimiento" / "cronograma.py",
        raiz / "seguimiento" / "api.py",
        raiz / "seguimiento" / "contrato.py",
    ):
        for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if (
                isinstance(n, ast.Set)
                and {e.value for e in n.elts if isinstance(e, ast.Constant)} & codigos
            ):
                sospechosos.append(f"{ruta.name}:{n.lineno}")
    assert not sospechosos, sospechosos


def test_no_hay_migraciones_pendientes(db):
    call_command("makemigrations", "--check", "--dry-run")


# --- configuración de BD ----------------------------------------------------------------------
def test_sqlite_por_defecto():
    d = construir_databases({}, LOCAL)["default"]
    assert d["ENGINE"].endswith("sqlite3") and d["OPTIONS"]["transaction_mode"] == "IMMEDIATE"


def test_postgresql_con_pool_desde_el_entorno():
    d = construir_databases({**PG, "JEJ_DB_PASSWORD": "x-de-prueba"}, LOCAL)["default"]
    assert d["ENGINE"].endswith("postgresql")
    assert d["OPTIONS"] == {"pool": {"min_size": 2, "max_size": 7}, "sslmode": "verify-full"}
    assert d["PASSWORD"] == "x-de-prueba"


@pytest.mark.parametrize(
    "quitar_o_cambiar",
    [
        {"JEJ_DB_POOL_MIN": None},
        {"JEJ_DB_POOL_MAX": None},
        {"JEJ_DB_POOL_MAX": "abc"},
        {"JEJ_DB_POOL_MIN": "0"},
        {"JEJ_DB_POOL_MAX": "1", "JEJ_DB_POOL_MIN": "2"},
        {"JEJ_DB_NAME": None},
        {"JEJ_DB_ENGINE": "mysql"},
        {"JEJ_DB_PASSWORD": None},
        {"JEJ_DB_SSLMODE": None},
        {"JEJ_DB_SSLMODE": "prefer"},
        {"JEJ_DB_SSLMODE": "disable"},
    ],
)
def test_postgresql_sin_pool_o_mal_configurado_falla_en_voz_alta(quitar_o_cambiar):
    env = {**PG, **quitar_o_cambiar}
    env = {k: v for k, v in env.items() if v is not None}
    with pytest.raises(ImproperlyConfigured):
        construir_databases(env, LOCAL)


def test_no_hay_credenciales_ni_pool_por_defecto_en_el_codigo():
    fuente = (Path(__file__).resolve().parents[2] / "config" / "settings" / "db.py").read_text(
        encoding="utf-8"
    )
    assert "JEJ_DB_POOL_MIN" in fuente and 'env.get("JEJ_DB_POOL' not in fuente


def test_alias_de_perfil_sin_migracion_y_con_kernel():
    from jej_kernel import seguimiento

    assert roles.PERFIL_AEROBIM["Coordinador BIM"] == {"COORDINADOR", "DIRECCION"}
    assert {r: roles.perfil_kernel(r) for r in roles.ROLES} == {
        "ADMIN": "AD",
        "DIRECCION": "CO",
        "COORDINADOR": "CO",
        "ESPECIALISTA": "PR",
        "MODELADOR": "PR",
        "TOPOGRAFO": "PR",
        "REVISOR": "RV",
        "CLIENTE_OBSERVADOR": "MA",
    }
    assert set(roles.PERFIL_KERNEL.values()) == set(seguimiento.ROLES)
    assert roles.perfil_kernel(None) is None and roles.perfil_kernel("X") is None
    assert (
        roles.nombre_perfil("DIRECCION") == "Coordinador BIM" and roles.nombre_perfil(None) is None
    )
    assert {r for r, _ in Membership.ROLES} == set(roles.ROLES)  # el modelo no cambió
