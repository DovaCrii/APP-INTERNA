import pytest
from jej_kernel import consulta_elementos as ce


def test_rango_de_tramos_del_fixture():
    assert ce.parsear("tramo:FX-L1-S01..S04") == [f"FX-L1-S0{i}" for i in (1, 2, 3, 4)]
    assert (
        ce.parsear("tramo:FX-L1-S05..S11")[-1] == "FX-L1-S11"
        and len(ce.parsear("tramo:FX-L1-S05..S11")) == 7
    )


def test_extremo_con_prefijo_completo_y_un_solo_elemento():
    assert ce.parsear("tramo:FX-L1-S01..FX-L1-S02") == ["FX-L1-S01", "FX-L1-S02"]
    assert ce.parsear("tramo:S3..S3") == ["S3"]


def test_ids_con_pipe_y_vacio():
    assert ce.parsear("ids:A|B-1|A") == ["A", "B-1"]  # sin repetidos
    assert ce.parsear("") == []


@pytest.mark.parametrize(
    "consulta",
    [
        "todos", "ids:", "ids:A||B", "ids:A B", "IDS:A", "tramo:S1..", "tramo:..S2", "tramo:A,B",
        "tramo:S04..S01", "tramo:S1..S10", "tramo:S01..T04", "tramo:S..S", "tramo:S1..S2..S3",
        "tramo:S1..S2|ids:A", "tramo:S1..S" + "9" * 7 + "0",
    ],
)  # fmt: skip
def test_otra_forma_se_rechaza(consulta):
    with pytest.raises(ce.ConsultaInvalida):
        ce.parsear(consulta)


def test_rango_desmesurado_se_rechaza():
    with pytest.raises(ce.ConsultaInvalida):
        ce.parsear("tramo:S0000001..S9999999")
