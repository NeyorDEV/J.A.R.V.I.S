"""Demandes vocales d'échecs : aucun son, aucun HUD (diffusion et parole captées)."""
import asyncio

import pytest

chess = pytest.importorskip("chess")

import core.shared as shared
import module.echecs_local as el
from module.chess_manager import ChessGame


@pytest.fixture
def envois(monkeypatch):
    recus = []

    async def diffuser(m):
        recus.append(m)

    monkeypatch.setattr(el, "diffuser_echecs", diffuser)
    monkeypatch.setattr(el, "parler", lambda *a, **k: None)
    monkeypatch.setattr(ChessGame, "calculate_thinking_time", lambda self: 0)
    monkeypatch.setattr(shared, "CHESS_GAME", None)
    monkeypatch.setattr(shared, "CHESS_GAME_ACTIVE", False)
    return recus


def dire(phrase):
    return asyncio.run(el.resoudre_echecs_localement(phrase))


def partie():
    shared.CHESS_GAME, shared.CHESS_GAME_ACTIVE = ChessGame(), True
    return shared.CHESS_GAME


@pytest.mark.parametrize("phrase", ["ferme les échecs", "ferme l'échiquier", "quitte le jeu d'échecs", "arrête la partie", "stop les echecs"])
def test_fermer(envois, phrase):
    partie()
    assert dire(phrase) and shared.CHESS_GAME is None
    assert envois[-1]["action"] == "chess_stop"


def test_quitte_le_jeu_sans_plateau(envois):
    assert dire("quitte le jeu") is None


def test_reafficher_garde_la_partie(envois):
    p = partie()
    dire("pion e4")
    assert dire("affiche l'échiquier")
    assert shared.CHESS_GAME is p and len(p.board.move_stack) == 2
    assert envois[-1]["player_color"] == "white"
    dire("nouvelle partie d'échecs")
    assert shared.CHESS_GAME is not p


@pytest.mark.parametrize("phrase,coup", [("e2 e4", "e2e4"), ("e 2 en e 4", "e2e4"), ("cavalier en f3", "g1f3"), ("pion e4", "e2e4")])
def test_coups(envois, phrase, coup):
    p = partie()
    assert dire(phrase)
    assert p.board.move_stack[0].uci() == coup


@pytest.mark.parametrize("phrase", ["je roque", "petit roque", "roque"])
def test_roque(envois, phrase):
    p = partie()
    p.board = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQK2R w KQkq - 0 1")
    dire(phrase)
    assert p.board.move_stack[0].uci() == "e1g1"


def test_coup_ambigu(envois):
    p = partie()
    p.board = chess.Board("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1")
    assert "depuis" in dire("cavalier d2") and not p.board.move_stack


def test_phrase_ordinaire_pendant_la_partie(envois):
    partie()
    assert dire("montre-moi la tour Eiffel sur le globe") is None
    assert dire("quelle heure est-il") is None


def test_fermeture_pendant_la_reflexion(envois, monkeypatch):
    partie()

    async def diffuser(m):
        if m["action"] == "chess_thinking":
            shared.CHESS_GAME = None

    monkeypatch.setattr(el, "diffuser_echecs", diffuser)
    assert "abandonnée" in dire("pion e4")


def test_ouverture_abandonnee_si_partie_remplacee(envois):
    ancienne = partie()
    ancienne.player_color = chess.BLACK
    nouvelle = partie()
    asyncio.run(el.jarvis_ouvre(ancienne, 0))
    assert not ancienne.board.move_stack and not nouvelle.board.move_stack
