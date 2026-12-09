"""Tareas del worker: llaman al kernel (sin lógica de dominio propia)."""

from django.tasks import task


@task()
def qa_changeset(changeset_pk: int) -> str:
    from core import audit
    from design.models import ChangeSet
    from jej_kernel import reglas
    from projects.models import ProjectParameters

    cs = ChangeSet.objects.select_related("line__project").get(pk=changeset_pk)
    proyecto = cs.line.project
    params = ProjectParameters.objects.filter(project=proyecto, estado="VIGENTE").first()
    if params is None:
        audit.registrar("QA_SIN_PARAMETROS", "ChangeSet", cs.cid, origen="JOB", proyecto=proyecto)
        return "QA_SIN_PARAMETROS"
    ref = {"proyecto": proyecto.codigo, "version": params.version}
    informe = reglas.evaluar(cs.route_model_resultante, params.datos["parametros"], ref)
    # update() directo: no pisa estado/version que cambian en paralelo.
    ChangeSet.objects.filter(pk=cs.pk).update(qa_informe=informe)
    audit.registrar(
        "QA_EJECUTADO", "ChangeSet", cs.cid, origen="JOB", proyecto=proyecto,
        despues={"publicable": informe["publicable"], "resumen": informe["resumen"]},
    )  # fmt: skip
    return "OK"
