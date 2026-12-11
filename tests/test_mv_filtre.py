"""Mémoire vivante, tâche 2 : rien de sensible ne part vers Gemini."""
from module.mv_filtre import nettoyer


def test_iban_masque():
    r = nettoyer("mon iban FR7630006000011234567890189 merci")
    assert "[masqué]" in r and "FR7630006000011234567890189" not in r


def test_carte_masquee():
    for t in ("carte 4970 1012 3456 7890", "carte 4970-1012-3456-7890", "carte 4970101234567890"):
        r = nettoyer(t)
        assert "[masqué]" in r and "7890" not in r, t


def test_code_masque():
    r = nettoyer("ton code : 483921 pour valider")
    assert "483921" not in r and "[masqué]" in r


def test_mot_de_passe_masque():
    r = nettoyer("le mot de passe du wifi est Abc123! ok")
    assert "Abc123!" not in r and "[masqué]" in r


def test_cle_api_masquee():
    for secret in ("sk-abcdefghijklmnopqrstuvwxyz123456", "ghp_abcdefghijklmnopqrstuvwxyz1234567890", "AIza" "SyA1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q",
                   "d41d8cd98f00b204e9800998ecf8427ed41d8cd98f00b204"):
        assert secret not in nettoyer(f"ma clé {secret} fin"), secret


def test_fenetre_banque_refusee():
    assert nettoyer("solde 100", "Mon compte - Crédit Agricole") is None


def test_texte_normal_inchange():
    assert nettoyer("Clara travaille sur le cortex depuis 2026") == "Clara travaille sur le cortex depuis 2026"


def test_texte_vide_donne_none():
    assert nettoyer("   ") is None
