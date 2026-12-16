"""Registre des actions du modèle : chaque action annoncée dans le prompt a un gestionnaire."""
import asyncio

import pytest

pytest.importorskip("pyatv")   # absent de la CI

from core import actions_ia, registre_actions  # noqa: F401 — l'import déclare toutes les actions


def test_actions_declarees_et_reservees():
    assert len(registre_actions.ACTIONS) > 90
    assert {"send_email", "pc_agent_task", "oublier", "dom_sequence"} <= registre_actions.RESERVEES
    assert "meteo" not in registre_actions.RESERVEES and registre_actions.RESERVEES <= set(registre_actions.ACTIONS)


def test_inconnue_et_doublon():
    assert asyncio.run(registre_actions.executer("n_existe_pas", {}, "{}", "", "")) is False
    with pytest.raises(ValueError):
        registre_actions.action("meteo")(lambda *a: None)
