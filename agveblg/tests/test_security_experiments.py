import pytest

from experiments.security_experiments import (
    SCENARIOS,
    run_experiment
)


# Her senaryo ayri bir otomatik test olarak calisir
@pytest.mark.parametrize(
    "scenario",
    list(SCENARIOS.keys())
)
def test_security_experiment(scenario):

    result = run_experiment(
        scenario
    )

    # Beklenen ve gerceklesen sonuc ayni olmali
    assert (
        result["observed"]
        == result["expected"]
    ), result["detail"]

    # Dogru guvenlik mekanizmasi calismali
    assert result["passed"] is True, (
        f"Deney basarisiz: {scenario} | "
        f"{result['detail']}"
    )

    # Normal model guncellemesi
    if scenario == "normal_update":

        assert result["before_version"] == 1

        assert result["after_version"] == 3

        assert result["model_preserved"] is False

        assert (
            result["active_model_output"]
            == "[30.0]"
        )

    # Tum saldiri ve hata senaryolari
    else:

        assert (
            result["before_version"]
            == result["after_version"]
        )

        assert (
            result["model_preserved"]
            is True
        )

    print(
        f"\n{scenario}: "
        "Guvenlik deneyi basarili."
    )