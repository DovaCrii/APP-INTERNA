"""Respuesta del revisor (ADR 0054, decisión 11). Solo datos FIXTURE."""

from __future__ import annotations

import re

import pytest
from accounts import servicios as cuentas
from accounts.models import Membership
from core import formato
from core.models import AuditEvent
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from projects.models import Project
from visor import emisiones, miniaturas, publicacion
from visor.models import (
    MENSAJE_MAX,
    Emision,
    ErrorInmutable,
    MiniaturaPaquete,
    PaqueteVisor,
    Respuesta,
)
from visor.servicios import ErrorVisor

from tests.django.test_visor_miniaturas import _png
from tests.viewer.ayudas import armar_mundo, cliente, persona


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_mundo(tmp_path, settings)
    m["membresia"] = Membership.objects.get(user=m["revisor"])
    return m


def _emitir(mundo, *membresias):
    return emisiones.emitir(
        mundo["paquete"], mundo["publicador"], list(membresias) or [mundo["membresia"]]
    )


def test_la_respuesta_no_cambia_ni_se_borra(mundo):
    r = Respuesta.objects.create(
        emision=_emitir(mundo), autor=mundo["revisor"], resultado=Respuesta.REVISADO
    )
    r.texto = "FIXTURE otro"
    for hacer in (r.save, r.delete, Respuesta.objects.all().delete):
        with pytest.raises(ErrorInmutable):
            hacer()
    with pytest.raises(ErrorInmutable):
        Respuesta.objects.update(texto="FIXTURE otro")
    assert list(Respuesta.objects.values_list("texto", flat=True)) == [""]


@pytest.mark.parametrize(("resultado", "texto"), [("OBSERVACIONES", ""), ("APROBADO", "FIXTURE")])
def test_la_base_rechaza_respuestas_invalidas(mundo, resultado, texto):
    emision = _emitir(mundo)
    with pytest.raises(IntegrityError), transaction.atomic():
        Respuesta.objects.create(
            emision=emision, autor=mundo["revisor"], resultado=resultado, texto=texto
        )
    assert not Respuesta.objects.exists()


def _registradas():
    return AuditEvent.objects.filter(accion="RESPUESTA_REGISTRADA")


def _responder(mundo, resultado="REVISADO", texto="", usuario=None):
    return emisiones.responder(mundo["paquete"], usuario or mundo["revisor"], resultado, texto)


def test_responder_corregir_y_reenviar(mundo):
    _emitir(mundo)
    primera = _responder(mundo, "OBSERVACIONES", " FIXTURE uno\r\ndos ")
    assert primera.texto == "FIXTURE uno\ndos"
    assert _responder(mundo, "OBSERVACIONES", "FIXTURE uno\ndos").pk == primera.pk
    assert _registradas().count() == 1
    segunda = _responder(mundo)
    assert segunda.pk != primera.pk and Respuesta.objects.count() == 2
    despues = _registradas().order_by("-pk").first().despues
    assert despues["resultado"] == "REVISADO" and despues["id"] == segunda.pk
    assert all("FIXTURE uno" not in str(e.despues) for e in _registradas())


def test_el_limite_cuenta_cada_salto_una_vez(mundo):
    justo = "a\r\n" + "b" * (MENSAJE_MAX - 2)
    mensaje = emisiones.emitir(
        mundo["paquete"], mundo["publicador"], [mundo["membresia"]], justo
    ).mensaje
    assert len(mensaje) == MENSAJE_MAX
    assert len(_responder(mundo, "OBSERVACIONES", justo).texto) == MENSAJE_MAX
    with pytest.raises(ErrorVisor, match="hasta 500 caracteres"):
        _responder(mundo, "OBSERVACIONES", justo + "c")


@pytest.mark.parametrize(
    ("resultado", "texto", "mensaje"),
    [
        ("", "", "Elija una respuesta."),
        ("APROBADO", "", "Elija una respuesta."),
        ("OBSERVACIONES", "  \r\n ", "Escriba sus observaciones."),
        ("REVISADO", "a\x00b", "caracteres de texto"),
    ],
)
def test_envio_invalido_no_deja_nada(mundo, resultado, texto, mensaje):
    _emitir(mundo)
    with pytest.raises(ErrorVisor, match=mensaje):
        _responder(mundo, resultado, texto)
    assert not Respuesta.objects.exists() and not _registradas().exists()


def _sin_destinatario(mundo):
    otro = persona("fx-r-dos", mundo["project"], "REVISOR")
    return {"usuario": otro}


def _publicador(mundo):
    return {"usuario": mundo["publicador"]}


def _admin(mundo):
    return {"usuario": mundo["admin"]}


def _ascendido(mundo):
    Membership.objects.filter(pk=mundo["membresia"].pk).update(rol="COORDINADOR")


def _cerrada(mundo):
    emisiones.cerrar(mundo["paquete"].emision, mundo["publicador"])


def _danada(mundo):
    p = PaqueteVisor.objects.get(pk=mundo["paquete"].pk)
    p.estado = PaqueteVisor.DANADO
    p.save()


def _retirada(mundo):
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE retiro")


def _proyecto_cerrado(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")


@pytest.mark.parametrize(
    "preparar",
    [_sin_destinatario, _publicador, _admin, _ascendido, _cerrada, _danada, _retirada,
     _proyecto_cerrado],
)  # fmt: skip
def test_quien_no_puede_no_deja_fila_ni_auditoria(mundo, preparar):
    _emitir(mundo)
    extra = preparar(mundo) or {}
    with pytest.raises(ErrorVisor):
        _responder(mundo, **extra)
    assert not Respuesta.objects.exists() and not _registradas().exists()


def _consultas(c, url) -> int:
    with CaptureQueriesContext(connection) as q:
        assert c.get(url).status_code == 200
    return len(q)


def test_las_consultas_no_crecen_con_archivos_ni_respuestas(mundo):
    _emitir(mundo)
    _responder(mundo)
    urls = [reverse("portal:inicio"), reverse("visor:visor", args=["FX-VIS"])]
    clientes = [cliente(mundo["publicador"]), cliente(mundo["revisor"])]
    antes = [_consultas(c, u) for c in clientes for u in urls]
    carpeta = mundo["carpeta"]
    for i in range(3):
        p = publicacion.publicar(
            mundo["project"], mundo["publicador"], mundo["origen"], carpeta, f"FIXTURE nube {i}"
        )
        emisiones.emitir(p, mundo["publicador"], [mundo["membresia"]])
        for resultado in ("REVISADO", "OBSERVACIONES", "REVISADO"):
            emisiones.responder(p, mundo["revisor"], resultado, f"FIXTURE {i}")
    assert [_consultas(c, u) for c in clientes for u in urls] == antes


def test_la_respuesta_de_una_version_no_cuenta_en_la_siguiente(mundo):
    _emitir(mundo)
    _responder(mundo)
    v2 = publicacion.publicar(
        mundo["project"],
        mundo["publicador"],
        mundo["origen"],
        mundo["carpeta"],
        "Patio norte",
        nueva_version=True,
    )
    emisiones.emitir(v2, mundo["publicador"], [mundo["membresia"]])
    html = cliente(mundo["revisor"]).get(reverse("portal:inicio")).content.decode()
    assert "Por revisar (1)" in html and "Respondidas" not in html
    lista = cliente(mundo["publicador"]).get(reverse("visor:visor", args=["FX-VIS"])).content
    assert "Respondieron 0 de 1" in lista.decode()


def _url(mundo, version=1, nombre="revision"):
    return reverse(f"visor:{nombre}", args=["FX-VIS", mundo["archivo"].pk, version])


def test_responder_y_corregir_en_la_pagina(mundo):
    _emitir(mundo)
    c = cliente(mundo["revisor"])
    html = c.get(_url(mundo)).content.decode()
    assert "Enviar respuesta" in html and " checked" not in html and " style=" not in html
    r = c.post(_url(mundo), {"texto": "FIXTURE a medias"})
    cuerpo = r.content.decode()
    assert r.status_code == 422 and "Elija una respuesta." in cuerpo and "a medias" in cuerpo
    r = c.post(_url(mundo), {"resultado": "OBSERVACIONES", "texto": " "})
    assert r.status_code == 422 and "Escriba sus observaciones." in r.content.decode()
    r = c.post(_url(mundo), {"resultado": "REVISADO", "texto": "a" * (MENSAJE_MAX + 1)})
    assert r.status_code == 422 and "hasta 500 caracteres de texto." in r.content.decode()
    assert not Respuesta.objects.exists()

    r = c.post(_url(mundo), {"resultado": "OBSERVACIONES", "texto": "<script>x</script>"})
    assert r.status_code == 302
    html = c.get(r["Location"]).content.decode()
    assert "Respuesta enviada." in html and "Guardar corrección" in html
    assert "Puede corregirla mientras la revisión siga abierta." in html
    assert "<script>x" not in html and "&lt;script&gt;x" in html
    r = c.post(_url(mundo), {"resultado": "REVISADO", "texto": ""})
    assert "Corrección guardada." in c.get(r["Location"]).content.decode()


def test_quien_no_es_destinatario_no_entra(mundo):
    _emitir(mundo)
    datos = {"resultado": "REVISADO"}
    for u, codigo in (
        (persona("fx-ajeno-r", mundo["ajeno"], "REVISOR"), 404),
        (persona("fx-no-elegido", mundo["project"], "REVISOR"), 404),
    ):
        c = cliente(u)
        assert c.get(_url(mundo)).status_code == codigo
        assert c.post(_url(mundo), datos).status_code == codigo
    for u in (mundo["publicador"], mundo["admin"]):
        c = cliente(u)
        r = c.get(_url(mundo))
        assert r.status_code == 302 and "/detalle/" in r["Location"]
        r = c.post(_url(mundo), datos)
        assert r.status_code == 403
        assert "Su rol no permite abrir esta página." in r.content.decode()
    c = cliente(mundo["revisor"])
    c.handler.enforce_csrf_checks = True
    assert c.post(_url(mundo), datos).status_code == 403
    assert not Respuesta.objects.exists()


def test_cerrada_y_danada_no_se_ve(mundo):
    emisiones.cerrar(_emitir(mundo), mundo["publicador"])
    _danada(mundo)
    c = cliente(mundo["revisor"])
    assert c.get(_url(mundo)).status_code == 404
    r = c.post(_url(mundo), {"resultado": "REVISADO"})
    assert r.status_code == 422 and "Patio norte" not in r.content.decode()


def test_cerrada_mientras_escribia(mundo):
    emision = _emitir(mundo)
    emisiones.cerrar(emision, mundo["publicador"])
    c = cliente(mundo["revisor"])
    assert c.get(_url(mundo)).status_code == 404
    r = c.post(_url(mundo), {"resultado": "REVISADO", "texto": "FIXTURE escrito"})
    html = r.content.decode()
    assert r.status_code == 422 and "La revisión se cerró y su respuesta no se guardó." in html
    assert "FIXTURE escrito" in html and "Patio norte" not in html
    assert not Respuesta.objects.exists()


@pytest.mark.parametrize(
    ("preparar", "aviso"),
    [(_proyecto_cerrado, "El proyecto está cerrado."), (_danada, "falló la verificación.")],
)
def test_solo_lectura(mundo, preparar, aviso):
    _emitir(mundo)
    _responder(mundo, "OBSERVACIONES", "FIXTURE previa")
    preparar(mundo)
    c = cliente(mundo["revisor"])
    r = c.get(_url(mundo))
    html = r.content.decode()
    assert r.status_code == 200 and aviso in html and "FIXTURE previa" in html
    assert 'name="resultado"' not in html
    assert c.post(_url(mundo), {"resultado": "REVISADO"}).status_code == 422
    assert Respuesta.objects.count() == 1


def test_cada_revisor_ve_solo_la_suya(mundo):
    otro = persona("fx-revisora-b", mundo["project"], "REVISOR")
    otro.first_name = "Nombreb"
    otro.save()
    _emitir(mundo, mundo["membresia"], Membership.objects.get(user=otro))
    _responder(mundo, "OBSERVACIONES", "FIXTURE secreto de B", usuario=otro)
    _responder(mundo, "REVISADO")  # la de A: sus filas no pueden mostrar la de B
    c = cliente(mundo["revisor"])
    urls = [reverse("portal:inicio"), reverse("visor:visor", args=["FX-VIS"]), _url(mundo)]
    for url in urls:
        html = c.get(url).content.decode()
        for ajeno in (
            "secreto de B",
            "Nombreb",
            "fx-revisora-b",
            "Respondieron",
        ):
            assert ajeno not in html, (url, ajeno)
    for url in urls[:2]:  # en Revisión el texto es una opción del formulario
        assert "Con observaciones" not in c.get(url).content.decode(), url


def test_indicadores_del_revisor(mundo):
    _emitir(mundo)
    c = cliente(mundo["revisor"])
    inicio, lista = reverse("portal:inicio"), reverse("visor:visor", args=["FX-VIS"])
    html = c.get(inicio).content.decode()
    assert "Por revisar (1)" in html and _url(mundo) in html
    html = c.get(lista).content.decode()
    assert "Falta su respuesta" in html and "Responder<" in html
    _responder(mundo, "OBSERVACIONES", "FIXTURE nota")
    html = c.get(inicio).content.decode()
    assert "Respondidas (1)" in html and "Ver respuesta" in html and "Con observaciones" in html
    assert "Ver respuesta" in c.get(lista).content.decode()


def test_quien_publica_ve_las_respuestas_y_se_conservan(mundo):
    emision = _emitir(mundo)
    c = cliente(mundo["publicador"])
    detalle = reverse("visor:detalle", args=["FX-VIS", mundo["archivo"].pk])
    html = c.get(detalle).content.decode()
    assert "Sin respuesta" in html and "Respondieron 0 de 1" in html
    assert "con observaciones" not in html
    _responder(mundo, "OBSERVACIONES", "FIXTURE primera")
    _responder(mundo, "OBSERVACIONES", "FIXTURE segunda")
    html = c.get(detalle).content.decode()
    assert "Respondieron 1 de 1 · 1 con observaciones" in html
    assert "FIXTURE segunda" in html and "Respuestas anteriores (1)" in html
    assert "1 con observaciones" in c.get(reverse("portal:inicio")).content.decode()
    cerrar = c.get(_url(mundo, nombre="cerrar")).content.decode()
    assert "Las respuestas se conservan." in cerrar

    emisiones.quitar_acceso(emision, mundo["publicador"], mundo["membresia"])
    html = c.get(detalle).content.decode()
    assert "Ya no tiene acceso" in html and "FIXTURE segunda" in html
    assert "Nadie tiene acceso." in html
    emisiones.cerrar(emision, mundo["publicador"])
    assert "FIXTURE segunda" in c.get(detalle).content.decode()

    v2 = publicacion.publicar(
        mundo["project"], mundo["publicador"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip
    emisiones.emitir(v2, mundo["publicador"], [mundo["membresia"]])
    html = c.get(f"{detalle}?version=1").content.decode()
    assert "Dejaron de verla" in html and "FIXTURE segunda" in html
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE retiro")
    assert "FIXTURE segunda" not in c.get(f"{detalle}?version=1").content.decode()


def _accesos(mundo, rol, project=None):
    """Cambia el acceso del revisor desde «Accesos», como quien administra."""
    url = reverse("portal:personas_accesos", args=["FX-VIS", mundo["membresia"].pk])
    r = cliente(mundo["admin"]).post(url, {f"p_{(project or mundo['project']).pk}": rol})
    assert r.status_code == 302


def test_dejar_de_ser_revisor_quita_lo_emitido_y_no_vuelve(mundo):
    emision = _emitir(mundo)
    _responder(mundo)
    # controles: el mismo rol, o un cambio en otro proyecto, no quitan nada
    otro = Project.objects.create(codigo="FX-DOS", nombre="Galpón FX")
    Membership.objects.create(user=mundo["admin"], project=otro, rol="ADMIN")
    _accesos(mundo, "REVISOR")
    _accesos(mundo, "COORDINADOR", otro)
    assert emision.destinatarios.count() == 1
    _accesos(mundo, "COORDINADOR")
    assert not emision.destinatarios.exists()
    _accesos(mundo, "REVISOR")
    assert not emision.destinatarios.exists()
    assert cliente(mundo["revisor"]).get(_url(mundo)).status_code == 404
    assert Respuesta.objects.count() == 1


def test_sin_emisiones_el_cambio_de_rol_no_borra(mundo, settings):
    """La plataforma (`VISOR_EMISIONES` apagado) se comporta como antes."""
    emision = _emitir(mundo)
    settings.VISOR_EMISIONES = False
    cuentas.asignar(mundo["revisor"], mundo["project"], "COORDINADOR", actor=mundo["admin"])
    assert emision.destinatarios.count() == 1


def test_accesos_avisa_al_dejar_de_ser_revisor(mundo):
    otro = Project.objects.create(codigo="FX-DOS", nombre="Galpón FX")
    Membership.objects.create(user=mundo["admin"], project=otro, rol="ADMIN")
    url = reverse("portal:personas_accesos", args=["FX-VIS", mundo["membresia"].pk])
    c = cliente(mundo["admin"])
    visible = '<p class="pierde" data-pierde>Perderá también los archivos emitidos.</p>'
    assert visible not in c.get(url).content.decode()
    # un envío rechazado devuelve la pantalla con lo marcado
    r = c.post(url, {f"p_{mundo['project'].pk}": "COORDINADOR", f"p_{otro.pk}": "ADMIN"})
    assert r.status_code == 422 and visible in r.content.decode()


def _instalar_visor(tmp_path, settings):
    """Un visor compilado FIXTURE: sin él la página no dibuja `#visor`."""
    settings.VISOR_DIR = tmp_path / "visor-fx"
    settings.VISOR_DIR.mkdir()
    (settings.VISOR_DIR / "v.js").write_text("// FIXTURE", encoding="utf-8")
    (settings.VISOR_DIR / "manifiesto-vite.json").write_text(
        '{"visor.html": {"file": "v.js"}}', encoding="utf-8"
    )


def test_la_pagina_del_visor_da_marca_al_revisor_y_miniatura_a_quien_publica(
    mundo, tmp_path, settings
):
    _instalar_visor(tmp_path, settings)
    _emitir(mundo)
    url = reverse("visor:abrir", args=["FX-VIS", mundo["archivo"].pk])
    revisor = cliente(mundo["revisor"]).get(url).content.decode()
    assert 'data-marca-agua="fx-revisor · ' in revisor and "data-miniatura" not in revisor
    publicador = cliente(mundo["publicador"]).get(url).content.decode()
    ruta = reverse("visor:miniatura", args=["FX-VIS", mundo["paquete"].uuid])
    assert f'data-miniatura="{ruta}"' in publicador and "data-marca-agua" not in publicador
    # control: sin emisiones (la plataforma) no aparece ninguno de los dos
    settings.VISOR_EMISIONES = False
    for u in (mundo["revisor"], mundo["publicador"]):
        html = cliente(u).get(url).content.decode()
        assert "data-marca-agua" not in html and "data-miniatura" not in html


def _pagina(mundo, usuario) -> str:
    url = reverse("visor:abrir", args=["FX-VIS", mundo["archivo"].pk])
    return cliente(usuario).get(url).content.decode()


def test_la_ruta_superior_del_visor_parte_en_archivos_3d(mundo, tmp_path, settings):
    _instalar_visor(tmp_path, settings)
    html = _pagina(mundo, mundo["publicador"])
    assert 'data-raiz="Archivos 3D"' in html and "Levantamiento Digital" not in html
    settings.VISOR_EMISIONES = False  # control: la plataforma queda igual
    assert "data-raiz" not in _pagina(mundo, mundo["publicador"])


def test_la_primera_miniatura_solo_la_pide_quien_publica_y_no_pisa(mundo, tmp_path, settings):
    _instalar_visor(tmp_path, settings)
    _emitir(mundo)
    ruta = reverse("visor:miniatura", args=["FX-VIS", mundo["paquete"].uuid])
    assert 'data-miniatura-falta="true"' in _pagina(mundo, mundo["publicador"])
    assert "data-miniatura" not in _pagina(mundo, mundo["revisor"])

    def enviar(usuario, tono, **extra):
        return cliente(usuario).post(ruta, _png(tono=tono), content_type="image/png", **extra)

    solo_si_falta = {"HTTP_IF_NONE_MATCH": "*"}
    assert enviar(mundo["revisor"], 1, **solo_si_falta).status_code == 403
    assert not MiniaturaPaquete.objects.exists()
    primera = enviar(mundo["publicador"], 1, **solo_si_falta)
    assert primera.status_code == 200
    assert enviar(mundo["publicador"], 2, **solo_si_falta).status_code == 412
    assert MiniaturaPaquete.objects.get().sha256 == primera.json()["sha256"]
    assert "data-miniatura-falta" not in _pagina(mundo, mundo["publicador"])
    assert enviar(mundo["publicador"], 2).status_code == 200  # «Usar como miniatura» sí la cambia


def test_proyecto_cerrado_no_fija_ni_pide_miniatura(mundo, tmp_path, settings):
    _instalar_visor(tmp_path, settings)
    ruta = reverse("visor:miniatura", args=["FX-VIS", mundo["paquete"].uuid])
    _proyecto_cerrado(mundo)
    assert "data-miniatura" not in _pagina(mundo, mundo["publicador"])
    r = cliente(mundo["publicador"]).post(ruta, _png(), content_type="image/png")
    assert r.status_code == 400 and not MiniaturaPaquete.objects.exists()
    with pytest.raises(ErrorVisor):
        miniaturas.fijar(mundo["paquete"], mundo["publicador"], _png())
    Project.objects.filter(pk=mundo["project"].pk).update(estado="ACTIVO")  # control
    r = cliente(mundo["publicador"]).post(ruta, _png(), content_type="image/png")
    assert r.status_code == 200 and MiniaturaPaquete.objects.count() == 1


def test_responder_desde_el_visor_solo_a_quien_puede(mundo, tmp_path, settings):
    _instalar_visor(tmp_path, settings)
    ruta = reverse("visor:revision", args=["FX-VIS", mundo["archivo"].pk, 1])
    _emitir(mundo)
    assert f'data-responder="{ruta}"' in _pagina(mundo, mundo["revisor"])
    assert "data-responder" not in _pagina(mundo, mundo["publicador"])
    _cerrada(mundo)  # controles: cerrada, proyecto cerrado y sin emisiones
    paquete_cerrado = cliente(mundo["revisor"]).get(
        reverse("visor:abrir", args=["FX-VIS", mundo["archivo"].pk])
    )
    assert "data-responder" not in paquete_cerrado.content.decode()


@pytest.mark.parametrize("control", [_proyecto_cerrado, _danada])
def test_responder_desde_el_visor_no_aparece(mundo, tmp_path, settings, control):
    _instalar_visor(tmp_path, settings)
    _emitir(mundo)
    control(mundo)
    r = cliente(mundo["revisor"]).get(reverse("visor:abrir", args=["FX-VIS", mundo["archivo"].pk]))
    assert "data-responder" not in r.content.decode()


def test_un_solo_principal_en_detalle_y_fecha_de_cierre(mundo):
    c = cliente(mundo["publicador"])
    url = reverse("visor:detalle", args=["FX-VIS", mundo["archivo"].pk])

    def principales() -> list[str]:
        return re.findall(r'class="boton principal"[^>]*>(\w+)<', c.get(url).content.decode())

    assert principales() == ["Emitir"]
    _proyecto_cerrado(mundo)
    assert principales() == ["Abrir"]
    Project.objects.filter(pk=mundo["project"].pk).update(estado="ACTIVO")
    _emitir(mundo)
    assert principales() == ["Abrir"]
    assert "Cerrada el" not in c.get(url).content.decode()
    _cerrada(mundo)
    assert principales() == ["Abrir"]
    mundo["paquete"].refresh_from_db()
    dia = formato.fecha_hora_cl(Emision.objects.get().cerrada_en)[:10]
    assert f"Cerrada el {dia}" in c.get(url).content.decode()
