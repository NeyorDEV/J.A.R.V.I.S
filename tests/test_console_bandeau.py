"""Le bandeau est dessiné par un fil de rich : une exception là le tue et la console reste figée."""
import sys
import types

import pytest

pytest.importorskip("rich")

from core import console_ui


@pytest.mark.parametrize("tableau", [True, False])
def test_bandeau_pendant_le_chargement_de_speech(tmp_path, monkeypatch, tableau):
    # un autre fil est en train d'importer core.speech : le module existe, ses attributs pas encore
    monkeypatch.setitem(sys.modules, "core.speech", types.ModuleType("core.speech"))
    c = console_ui._Console(False, str(tmp_path / "run.log"))
    c.tableau = tableau
    assert c._bandeau() is not None
