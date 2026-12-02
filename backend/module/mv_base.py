"""Mémoire vivante : base SQLite du graphe (entités, faits, relations, file d'extraction).

Une seule connexion partagée entre threads, protégée par un verrou (le travailleur d'extraction et le rappel écrivent et lisent en même temps).
Lots suivants : consolidation (lot 3), cortex et voix (lot 4) liront ces mêmes tables.
"""

import json
import re
import sqlite3
import threading
import time
import unicodedata

TYPES = ("personne", "projet", "lieu", "appli", "sujet", "organisation", "objet")
MAX_TENTATIVES = 3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entites (
    id INTEGER PRIMARY KEY, nom TEXT NOT NULL, nom_norm TEXT NOT NULL UNIQUE, type TEXT NOT NULL, resume TEXT NOT NULL DEFAULT '',
    importance REAL NOT NULL DEFAULT 0.5, premier REAL NOT NULL, dernier REAL NOT NULL, usages INTEGER NOT NULL DEFAULT 0, sensible INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS entite_alias (alias_norm TEXT PRIMARY KEY, entite_id INTEGER NOT NULL REFERENCES entites(id));
CREATE TABLE IF NOT EXISTS faits (
    id INTEGER PRIMARY KEY, texte TEXT NOT NULL, cle TEXT NOT NULL UNIQUE, source TEXT NOT NULL, confiance REAL NOT NULL DEFAULT 0.7,
    horodatage REAL NOT NULL, etat TEXT NOT NULL DEFAULT 'actif', usages INTEGER NOT NULL DEFAULT 1, remplace INTEGER, confirme INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS fait_entites (fait_id INTEGER NOT NULL REFERENCES faits(id), entite_id INTEGER NOT NULL REFERENCES entites(id), PRIMARY KEY (fait_id, entite_id));
CREATE TABLE IF NOT EXISTS relations (
    id INTEGER PRIMARY KEY, a INTEGER NOT NULL REFERENCES entites(id), type TEXT NOT NULL, b INTEGER NOT NULL REFERENCES entites(id), source TEXT NOT NULL,
    confiance REAL NOT NULL DEFAULT 0.7, confirmee INTEGER NOT NULL DEFAULT 0, etat TEXT NOT NULL DEFAULT 'actif', UNIQUE (a, type, b));
CREATE TABLE IF NOT EXISTS evenements (id INTEGER PRIMARY KEY, fait_id INTEGER NOT NULL REFERENCES faits(id), horodatage REAL NOT NULL);
CREATE TABLE IF NOT EXISTS file_extraction (id INTEGER PRIMARY KEY, texte TEXT NOT NULL, source TEXT NOT NULL, tentatives INTEGER NOT NULL DEFAULT 0, cree REAL NOT NULL);
CREATE TABLE IF NOT EXISTS meta (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_fait_entites_e ON fait_entites(entite_id);
CREATE INDEX IF NOT EXISTS idx_relations_b ON relations(b);
"""


def normaliser(s: str) -> str:
    """Minuscules, sans accents, espaces simples (« Éloïse  Sœur » -> « eloise soeur »)."""
    s = (s or "").lower().replace("œ", "oe").replace("æ", "ae")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip()


class Base:
    def __init__(self, chemin: str):
        self._verrou = threading.RLock()
        self._c = sqlite3.connect(chemin, check_same_thread=False)
        self._c.execute("PRAGMA foreign_keys=ON")
        self._c.executescript(_SCHEMA)
        for table, colonne, definition in (("faits", "confirme", "INTEGER NOT NULL DEFAULT 0"), ("relations", "etat", "TEXT NOT NULL DEFAULT 'actif'")):   # bases du lot 1
            if colonne not in {r[1] for r in self._c.execute(f"PRAGMA table_info({table})")}:
                self._c.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {definition}")
        self._c.commit()

    # ── accès brut (aussi utilisé par les tests et les lots suivants) ──
    def _un(self, sql: str, params=()):
        with self._verrou:
            return self._c.execute(sql, params).fetchone()

    def _tous(self, sql: str, params=()):
        with self._verrou:
            return self._c.execute(sql, params).fetchall()

    def _ecrire(self, sql: str, params=()) -> int:
        with self._verrou:
            cur = self._c.execute(sql, params)
            self._c.commit()
            return cur.lastrowid

    # ── entités ──
    def upsert_entite(self, nom: str, type_: str, alias=(), resume: str = "") -> int:
        nom = (nom or "").strip()[:80]
        norm = normaliser(nom)
        if not norm:
            raise ValueError("nom d'entité vide")
        type_ = type_ if type_ in TYPES else "sujet"
        maintenant = time.time()
        with self._verrou:
            ligne = self._c.execute("SELECT id FROM entites WHERE nom_norm=?", (norm,)).fetchone() \
                or self._c.execute("SELECT entite_id FROM entite_alias WHERE alias_norm=?", (norm,)).fetchone()
            if ligne:
                eid = ligne[0]
                self._c.execute("UPDATE entites SET dernier=?, resume=CASE WHEN ?<>'' THEN ? ELSE resume END WHERE id=?", (maintenant, resume, resume[:300], eid))
            else:
                eid = self._c.execute("INSERT INTO entites (nom, nom_norm, type, resume, premier, dernier) VALUES (?,?,?,?,?,?)",
                                      (nom, norm, type_, resume[:300], maintenant, maintenant)).lastrowid
            for a in alias:
                an = normaliser(a)
                if an and an != norm:
                    self._c.execute("INSERT OR IGNORE INTO entite_alias (alias_norm, entite_id) VALUES (?,?)", (an, eid))
            self._c.commit()
            return eid

    def trouver_entites(self, texte: str) -> list:
        """Ids des entités citées (nom ou alias en mots entiers), dans l'ordre d'apparition dans le texte."""
        t = normaliser(texte)
        if not t:
            return []
        trouves = {}
        for eid, nom in self._tous("SELECT id, nom_norm FROM entites") + [(r[1], r[0]) for r in self._tous("SELECT alias_norm, entite_id FROM entite_alias")]:
            m = re.search(r"(?<!\w)" + re.escape(nom) + r"(?!\w)", t)
            if m and (eid not in trouves or m.start() < trouves[eid]):
                trouves[eid] = m.start()
        return sorted(trouves, key=trouves.get)

    def noter_usage(self, entite_ids) -> None:
        with self._verrou:
            for eid in entite_ids:
                self._c.execute("UPDATE entites SET usages=usages+1, dernier=? WHERE id=?", (time.time(), eid))
            self._c.commit()

    # ── faits et relations ──
    def ajouter_fait(self, texte: str, entites, source: str, confiance: float = 0.7, horodatage=None) -> int:
        texte = (texte or "").strip()[:300]
        ids = sorted(set(entites))
        cle = normaliser(texte) + "|" + ",".join(str(i) for i in ids)
        with self._verrou:
            ligne = self._c.execute("SELECT id FROM faits WHERE cle=?", (cle,)).fetchone()
            if ligne:   # redit : le fait redevient actif (archivé ou remplacé auparavant)
                self._c.execute("UPDATE faits SET usages=usages+1, etat='actif', horodatage=? WHERE id=?", (time.time() if horodatage is None else horodatage, ligne[0]))
                self._c.commit()
                return ligne[0]
            fid = self._c.execute("INSERT INTO faits (texte, cle, source, confiance, horodatage) VALUES (?,?,?,?,?)",
                                  (texte, cle, source, confiance, time.time() if horodatage is None else horodatage)).lastrowid
            self._c.executemany("INSERT OR IGNORE INTO fait_entites (fait_id, entite_id) VALUES (?,?)", [(fid, i) for i in ids])
            self._c.commit()
            return fid

    def ajouter_relation(self, a: int, type_: str, b: int, source: str, confiance: float = 0.7) -> int:
        type_ = (type_ or "").strip()[:60]
        with self._verrou:
            ligne = self._c.execute("SELECT id FROM relations WHERE a=? AND type=? AND b=?", (a, type_, b)).fetchone()
            if ligne:
                self._c.execute("UPDATE relations SET etat='actif' WHERE id=?", (ligne[0],))
                self._c.commit()
                return ligne[0]
            rid = self._c.execute("INSERT INTO relations (a, type, b, source, confiance) VALUES (?,?,?,?,?)", (a, type_, b, source, confiance)).lastrowid
            self._c.commit()
            return rid

    def voisinage(self, entite_id: int, max_faits: int = 6) -> dict:
        e = self._un("SELECT id, nom, type, resume FROM entites WHERE id=?", (entite_id,))
        if not e:
            return {"entite": None, "faits": [], "relations": []}
        faits = [r[0] for r in self._tous(
            "SELECT f.texte FROM faits f JOIN fait_entites fe ON fe.fait_id=f.id WHERE fe.entite_id=? AND f.etat='actif' ORDER BY f.horodatage DESC, f.id DESC LIMIT ?",
            (entite_id, max_faits))]
        rels = [(t, n, True) for t, n in self._tous("SELECT r.type, e.nom FROM relations r JOIN entites e ON e.id=r.b WHERE r.a=? AND r.etat='actif'", (entite_id,))]
        rels += [(t, n, False) for t, n in self._tous("SELECT r.type, e.nom FROM relations r JOIN entites e ON e.id=r.a WHERE r.b=? AND r.etat='actif'", (entite_id,))]
        return {"entite": {"id": e[0], "nom": e[1], "type": e[2], "resume": e[3]}, "faits": faits, "relations": rels}

    def confirmer_fait(self, fait_id: int) -> None:
        """Un fait confirmé par l'utilisateur ne s'estompe plus."""
        self._ecrire("UPDATE faits SET confirme=1, etat='actif' WHERE id=?", (fait_id,))

    def fusionner(self, garde: int, absorbe: int) -> None:
        """Verse l'entité `absorbe` dans `garde` (faits, relations, alias, usages) puis la supprime ; son nom devient un alias."""
        with self._verrou:
            a = self._c.execute("SELECT nom_norm, usages, premier, dernier, resume FROM entites WHERE id=?", (absorbe,)).fetchone()
            if not a or garde == absorbe:
                return
            self._c.execute("UPDATE OR IGNORE fait_entites SET entite_id=? WHERE entite_id=?", (garde, absorbe))
            self._c.execute("DELETE FROM fait_entites WHERE entite_id=?", (absorbe,))
            for rid, ra, rb in self._c.execute("SELECT id, a, b FROM relations WHERE a=? OR b=?", (absorbe, absorbe)).fetchall():
                na, nb = (garde if ra == absorbe else ra), (garde if rb == absorbe else rb)
                if na != nb:
                    self._c.execute("UPDATE OR IGNORE relations SET a=?, b=? WHERE id=?", (na, nb, rid))
            self._c.execute("DELETE FROM relations WHERE a=? OR b=?", (absorbe, absorbe))
            self._c.execute("UPDATE entite_alias SET entite_id=? WHERE entite_id=?", (garde, absorbe))
            self._c.execute("INSERT OR IGNORE INTO entite_alias (alias_norm, entite_id) VALUES (?,?)", (a[0], garde))
            self._c.execute("UPDATE entites SET usages=usages+?, premier=MIN(premier,?), dernier=MAX(dernier,?), resume=CASE WHEN resume='' THEN ? ELSE resume END WHERE id=?",
                            (a[1], a[2], a[3], a[4], garde))
            self._c.execute("DELETE FROM entites WHERE id=?", (absorbe,))
            self._c.commit()

    def purger_abandonnes(self, avant: float, tentatives_max: int) -> int:
        with self._verrou:
            n = self._c.execute("DELETE FROM file_extraction WHERE tentatives>=? AND cree<?", (tentatives_max, avant)).rowcount
            self._c.commit()
            return n

    # ── file d'extraction ──
    def enfiler(self, texte: str, source: str) -> int:
        return self._ecrire("INSERT INTO file_extraction (texte, source, cree) VALUES (?,?,?)", (texte, source, time.time()))

    def prochains(self, n: int) -> list:
        return [{"id": i, "texte": t, "source": s} for i, t, s in self._tous(
            "SELECT id, texte, source FROM file_extraction WHERE tentatives<? ORDER BY id LIMIT ?", (MAX_TENTATIVES, n))]

    def terminer(self, id_: int, ok: bool) -> None:
        if ok:
            self._ecrire("DELETE FROM file_extraction WHERE id=?", (id_,))
        else:
            self._ecrire("UPDATE file_extraction SET tentatives=tentatives+1 WHERE id=?", (id_,))

    # ── méta (drapeaux : reprise de l'existant, etc.) ──
    def meta(self, cle: str):
        r = self._un("SELECT valeur FROM meta WHERE cle=?", (cle,))
        return json.loads(r[0]) if r else None

    def definir_meta(self, cle: str, valeur) -> None:
        self._ecrire("INSERT INTO meta (cle, valeur) VALUES (?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (cle, json.dumps(valeur)))
