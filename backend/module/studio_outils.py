"""studio_outils.py — Studio de création : exécute un outil de l'agent développeur APRÈS classement (studio_regles), autorisation (voix + HUD) et journal.

`OutilsDev.executer(nom, args)` rend toujours un texte court pour le modèle : un échec commence par « Refusé », « Erreur », « Impossible » ou « Aucun ».
Le journal ne reçoit jamais le contenu des fichiers.
"""
import asyncio
import json
import os
import re
import shutil

from module.agent_boucle import autorisation
from module import studio_regles as regles
from module.studio_projets import _EXCLUS, Projets

OUTILS_FICHIERS = {"lister_projet", "lire", "ecrire", "renommer", "supprimer", "figer_version", "versions", "revenir", "comparer", "supprimer_projet"}
OUTILS_EXECUTION = {"executer", "tester", "installer_paquets", "activer_execution", "apercu", "arreter_apercu", "capture_apercu"}
_PAQUET = re.compile(r"[A-Za-z0-9_.@/\-]+(?:==[\w.\-]+)?")
OUTILS_AUTRES = {"verifier_site", "generer_image", "essai_site", "chercher_doc", "promouvoir_competence", "nommer_projet", "noter", "attendre", "terminer"}
OUTILS = OUTILS_FICHIERS | OUTILS_EXECUTION | OUTILS_AUTRES
MAX_LECTURE = 8000
MAX_ECRITURE = 500_000
_RESERVES = {".git", ".versions"}


class OutilsDev:
    def __init__(self, projets: Projets, projet: str, confirmer, journal, executeur=None, ctx_docker=lambda: "absent", preparer=None, capturer=None, dossier_competences=None, generateur=None, essayeur=None, hote=None):
        """confirmer : coroutine(question) -> bool ; journal : fonction(evenement, **details) ; executeur : ExecuteurDocker (ou faux) ; ctx_docker : fonction -> 'pret'|'arrete'|'absent'."""
        self.projets, self.projet, self._confirmer, self._journal = projets, projet, confirmer, journal
        self.executeur, self.ctx_docker = executeur, ctx_docker
        self.hote = hote                 # fonction(dossier, commande, delai) -> Resultat : Python sur le PC quand Docker n'est pas prêt
        self.sur_attente = None          # fonction(en_attente: bool, question: str) : prévient le panneau du HUD
        self.reseau_autorise = False     # accord réseau retenu pour la tâche
        self.derniere_sortie = ""
        self._image = None               # capture de l'aperçu, donnée au modèle avec la prochaine vue
        self._preparer = preparer        # coroutine(confirmer) -> (état, phrase) ; défaut : studio_execution.preparer_docker
        self.tests_ok = False            # les tests ont passé depuis la dernière modification
        self.tests_lances = False        # `tester` a tourné au moins une fois
        self.dernier_code = None         # code de sortie de la dernière exécution (None : rien n'a tourné)
        self.ci_ecrite = False
        self._docker_propose = False     # l'installation / le démarrage de Docker n'est proposé qu'une fois par tâche
        self._capturer = capturer        # fonction(url) -> bytes PNG ; défaut : studio_apercu.capturer_playwright
        self._statique = None            # ServeurStatique en cours
        self._generateur = generateur    # fonction(prompt) -> data URI ou None ; défaut : module.image_generator.generer_image_ia
        self._essayeur = essayeur        # fonction(url) -> liste de problèmes ; défaut : studio_essai.essayer_site (Chromium)
        self.essai_ok = False            # l'essai navigateur est propre depuis la dernière modification
        self.essai_indisponible = False  # Chromium ne démarre pas : l'essai ne bloque plus `terminer`
        self.nb_images = 0               # images générées pendant la tâche (12 au plus)
        self._dossier_competences = dossier_competences   # défaut : module.skills.DOSSIER_SKILLS (data/skills)
        self.apercu = None               # {"type", "url"} de l'aperçu en cours (affiché par le panneau du HUD)

    def prendre_image(self):
        """La capture à joindre à la prochaine vue (une seule fois), ou None."""
        image, self._image = self._image, None
        return image

    def arreter_apercu_sync(self) -> None:
        """Coupe l'aperçu statique en cours (les conteneurs de serveur sont coupés par executeur.arreter_tout)."""
        if self._statique is not None:
            self._statique.arreter()
            self._statique = None
        self.apercu = None

    @property
    def dossier(self) -> str:
        return self.projets.dossier(self.projet)

    def _chemin(self, relatif: str) -> str:
        c = regles.chemin_dans_projet(self.dossier, relatif)
        racine = os.path.realpath(self.dossier)
        if set(os.path.relpath(c, racine).replace("\\", "/").lower().split("/")) & _RESERVES:
            raise ValueError("dossier réservé du suivi des versions")
        return c

    def _contexte(self) -> dict:
        try:
            modifie = self.projets.modifie(self.projet)
        except Exception:  # noqa: BLE001
            modifie = False
        return {"docker": self.ctx_docker(), "reseau_autorise": self.reseau_autorise, "modifie": modifie}

    async def executer(self, nom: str, args: dict) -> str:
        args = dict(args or {})
        if nom not in OUTILS:
            return f"Erreur : outil inconnu : {nom}."
        verdict, phrase = regles.classer(nom, args, self._contexte())
        if verdict == regles.INTERDIT:
            return f"Refusé : {phrase}."
        if verdict == regles.AUTORISER:
            accepte = await autorisation(self._confirmer, self.sur_attente, phrase)
            self._journal("studio_autorisation", outil=nom, projet=self.projet, accepte=accepte)
            if not accepte:
                return "Refusé : l'utilisateur n'a pas autorisé cette action."
            if nom in ("executer", "tester", "installer_paquets", "apercu"):
                self.reseau_autorise = True
        gestionnaire = getattr(self, "_o_" + nom, None)
        if gestionnaire is None:
            return "Impossible : outil indisponible."
        try:
            resultat = gestionnaire(args)
            if hasattr(resultat, "__await__"):
                resultat = await resultat
        except ValueError as e:
            resultat = f"Refusé : {e}."
        except FileNotFoundError:
            resultat = "Aucun fichier ou projet de ce nom."
        except Exception as e:  # noqa: BLE001
            resultat = f"Erreur : {type(e).__name__}."
        if nom in ("ecrire", "renommer", "supprimer", "revenir") and not resultat.startswith(("Refusé", "Erreur", "Aucun")):
            self.tests_ok = False   # les tests doivent repasser après toute modification
            self.essai_ok = False   # et l'essai navigateur aussi
        self._journal("studio_outil", outil=nom, projet=self.projet, chemin=str(args.get("chemin", ""))[:120])
        return resultat

    # ── fichiers ─────────────────────────────────────────────────────────────────
    def _o_lister_projet(self, a: dict) -> str:
        base = self._chemin(a.get("chemin") or ".")
        racine = os.path.realpath(self.dossier)
        lignes = []
        for dossier, sous, fichiers in os.walk(base):
            sous[:] = sorted(s for s in sous if s not in _EXCLUS)
            for f in sorted(fichiers):
                p = os.path.join(dossier, f)
                lignes.append(f"{os.path.relpath(p, racine).replace(os.sep, '/')} ({os.path.getsize(p)} o)")
            if len(lignes) >= 200:
                break
        return "\n".join(lignes[:200]) or "Aucun fichier dans le projet."

    def _o_lire(self, a: dict) -> str:
        p = self._chemin(a.get("chemin", ""))
        with open(p, encoding="utf-8", errors="replace") as f:
            t = f.read(MAX_LECTURE + 1)
        return t[:MAX_LECTURE] + ("\n[… tronqué à 8000 caractères]" if len(t) > MAX_LECTURE else "")

    def _o_ecrire(self, a: dict) -> str:
        texte = a.get("texte", "")
        if not isinstance(texte, str) or len(texte) > MAX_ECRITURE:
            raise ValueError("texte absent ou trop long")
        p = self._chemin(a.get("chemin", ""))
        if os.path.isdir(p):
            raise ValueError("c'est un dossier")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(texte)
        return f"Écrit : {a['chemin']} ({len(texte)} caractères)."

    def _o_renommer(self, a: dict) -> str:
        src, dst = self._chemin(a.get("chemin", "")), self._chemin(a.get("nouveau_chemin", ""))
        if os.path.exists(dst):
            raise ValueError("la cible existe déjà")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.replace(src, dst)
        return "Renommé."

    def _o_supprimer(self, a: dict) -> str:
        p = self._chemin(a.get("chemin", ""))
        if os.path.realpath(p) == os.path.realpath(self.dossier):
            raise ValueError("pas le projet entier ici")
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        return "Supprimé."

    # ── exécution (dans Docker seulement) ────────────────────────────────────────
    async def _docker_pret(self, proposer: bool = True) -> "str | None":
        """None si l'exécution est possible ; sinon la phrase « Impossible : … » pour le modèle."""
        etat = self.ctx_docker()
        if etat == "pret" and self.executeur is not None:
            return None
        if proposer and not self._docker_propose and self.executeur is not None:
            self._docker_propose = True

            async def confirmer(question):   # le panneau s'efface pendant la question (sinon il se superpose à la boîte OUI / NON)
                return await autorisation(self._confirmer, self.sur_attente, question)

            if self._preparer is None:
                from module.studio_execution import preparer_docker
                etat, phrase = await preparer_docker(confirmer)
            else:
                etat, phrase = await self._preparer(confirmer)
            self._journal("studio_docker", etat=etat)
            if etat == "pret":
                return None
            return f"Impossible : Docker n'est pas prêt ({etat}). {phrase} Écris et versionne seulement ; dis-le dans ton compte rendu."
        return f"Impossible : Docker n'est pas prêt ({etat}). Le studio écrit et versionne seulement."

    async def _o_activer_execution(self, a: dict) -> str:
        r = await self._docker_pret()
        return r or "Docker est prêt : les outils d'exécution sont disponibles."

    async def _lancer(self, commande: str, reseau: bool, delai: float = 120) -> str:
        if self.hote is not None and self.ctx_docker() != "pret":
            res = await asyncio.to_thread(self.hote, self.dossier, commande, delai)
            reseau = False
        else:
            r = await self._docker_pret()
            if r:
                return r
            res = await asyncio.to_thread(self.executeur.executer, self.dossier, commande, bool(reseau), delai)
        self._journal("studio_execution", projet=self.projet, commande=commande[:200], duree=round(res.duree, 1), code=res.code, reseau=bool(reseau))
        self.derniere_sortie = res.sortie
        self.dernier_code = res.code
        etiquette = "Délai dépassé" if res.delai_depasse else f"Code de sortie {res.code}"
        return f"{etiquette} ({res.duree:.1f} s).\n{res.sortie}".strip()

    async def _o_executer(self, a: dict) -> str:
        commande = a.get("commande")
        if not isinstance(commande, str) or not commande.strip() or len(commande) > 2000:
            raise ValueError("commande absente ou trop longue")
        return await self._lancer(commande.strip(), bool(a.get("reseau")))

    async def _o_tester(self, a: dict) -> str:
        d = self.dossier
        if os.path.exists(os.path.join(d, "package.json")):
            commande = "npm test"
        elif os.path.isdir(os.path.join(d, ".deps", "pytest")):
            commande = "python -m pytest -q"
        elif os.path.isdir(os.path.join(d, "tests")) and self.a_des_tests():
            commande = "python -m unittest discover -s tests -q"
        elif self.a_des_tests():
            commande = "python -m unittest discover -q"
        else:
            return "Aucun test trouvé dans le projet : écris-en (tests/test_*.py ou un script npm test)."
        self.dernier_code = None
        r = await self._lancer(commande, False)
        if self.dernier_code is not None:
            self.tests_lances, self.tests_ok = True, self.dernier_code == 0
        return r

    async def _o_installer_paquets(self, a: dict) -> str:
        gestionnaire, paquets = a.get("gestionnaire"), a.get("paquets")
        if gestionnaire not in ("pip", "npm") or not isinstance(paquets, list) or not 0 < len(paquets) <= 20:
            raise ValueError("gestionnaire (pip ou npm) et 1 à 20 paquets attendus")
        for p in paquets:
            if not isinstance(p, str) or p.startswith("-") or "://" in p or not _PAQUET.fullmatch(p):
                raise ValueError(f"nom de paquet refusé : {str(p)[:40]!r}")
        if gestionnaire == "pip":
            commande = "pip install --no-cache-dir --target /work/.deps " + " ".join(paquets)
        else:
            commande = "npm install --no-audit --no-fund " + " ".join(paquets)
        return await self._lancer(commande, True, delai=300)

    # ── aperçu ───────────────────────────────────────────────────────────────────
    async def _o_apercu(self, a: dict) -> str:
        genre = a.get("type")
        if genre == "sortie":
            return self.derniere_sortie or "Aucune sortie : lance d'abord une commande."
        if genre == "site":
            if not os.path.exists(os.path.join(self.dossier, "index.html")):
                return "Aucun index.html dans le projet : crée-le d'abord."
            self.arreter_apercu_sync()
            from module.studio_apercu import ServeurStatique
            self._statique = ServeurStatique(self.dossier)
            self._statique.demarrer()
            self.apercu = {"type": "site", "url": self._statique.url}
            return f"Aperçu du site disponible : {self._statique.url}"
        if genre == "serveur":
            commande, port = a.get("commande"), a.get("port")
            if not isinstance(commande, str) or not commande.strip() or not isinstance(port, (int, float)) or not 1024 <= int(port) <= 65535:
                raise ValueError("commande et port (1024 à 65535) attendus")
            r = await self._docker_pret()
            if r:
                return r
            self.arreter_apercu_sync()
            await asyncio.to_thread(self.executeur.lancer_serveur, self.dossier, commande.strip(), int(port))
            self.apercu = {"type": "serveur", "url": f"http://127.0.0.1:{int(port)}/"}
            return f"Serveur lancé dans Docker : {self.apercu['url']}"
        raise ValueError("type d'aperçu : site, serveur ou sortie")

    async def _o_arreter_apercu(self, a: dict) -> str:
        etait = self.apercu is not None
        self.arreter_apercu_sync()
        if self.executeur is not None:
            await asyncio.to_thread(self.executeur.arreter_tout)
        return "Aperçu arrêté." if etait else "Aucun aperçu en cours."

    async def _o_capture_apercu(self, a: dict) -> str:
        if not self.apercu:
            return "Aucun aperçu en cours : appelle d'abord apercu."
        if self._capturer is None:
            from module.studio_apercu import capturer_playwright
            self._capturer = capturer_playwright
        largeur = a.get("largeur", 1280)
        if not isinstance(largeur, (int, float)) or not 320 <= int(largeur) <= 1920:
            raise ValueError("largeur entre 320 et 1920")
        self._image = await asyncio.to_thread(self._capturer, self.apercu["url"], int(largeur))
        return f"Capture de la page entière à {int(largeur)} px de large jointe à la prochaine vue."

    # ── bibliothèque ─────────────────────────────────────────────────────────────
    def _o_promouvoir_competence(self, a: dict) -> str:
        """Copie le projet dans data/skills/<nom>/scripts/ avec un SKILL.md. N'approuve JAMAIS : l'approbation (empreinte) reste à l'utilisateur."""
        from module import skills
        nom = str(a.get("nom", "")).strip().lower()
        if not skills._NOM_VALIDE.match(nom):
            raise ValueError("nom de compétence invalide (minuscules, chiffres, - et _)")
        script = str(a.get("script") or "main.py").strip()
        if not script.endswith(".py"):
            raise ValueError("le script d'entrée doit être un fichier .py")
        self._chemin(script)
        if not os.path.isfile(os.path.join(self.dossier, script)):
            raise FileNotFoundError(script)
        racine = self._dossier_competences or skills.DOSSIER_SKILLS
        cible = os.path.join(racine, nom)
        if os.path.exists(cible):
            raise ValueError("une compétence de ce nom existe déjà")
        ligne = lambda t: re.sub(r"\s+", " ", str(t or "")).strip()[:200]   # noqa: E731 — une seule ligne : l'en-tête de SKILL.md est ligne par ligne
        os.makedirs(cible)
        shutil.copytree(self.dossier, os.path.join(cible, "scripts"), ignore=shutil.ignore_patterns(*_EXCLUS, ".gitignore"))
        entete = [f"name: {nom}", f"description: {ligne(a.get('description')) or 'Compétence créée par le studio.'}"]
        if ligne(a.get("declencheurs")):
            entete.append(f"declencheurs: {ligne(a.get('declencheurs'))}")
        entete += [f"script: scripts/{script.replace(chr(92), '/')}", "timeout: 30"]
        corps = "---\n" + "\n".join(entete) + f"\n---\n\nCompétence créée par le studio de création à partir du projet « {self.projet} ».\n"
        with open(os.path.join(cible, "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(corps)
        return (f"Compétence « {nom} » copiée, NON approuvée. Elle tournera sur le PC avec les droits de l'utilisateur (pas dans Docker, sans les paquets du projet, "
                f"sans import entre fichiers) : l'utilisateur doit la relire puis dire « approuve la compétence {nom} ».")

    # ── sites : contrôle statique et images ──────────────────────────────────────
    def _o_verifier_site(self, a: dict) -> str:
        from module.studio_site import verifier_site
        p = verifier_site(self.dossier)
        return "Site propre : aucun problème trouvé." if not p else f"{len(p)} problème(s) à corriger :\n- " + "\n- ".join(p)

    async def _o_generer_image(self, a: dict) -> str:
        """Image générée par la fonction d'image de JARVIS (Cloudflare FLUX, repli Pollinations) et écrite dans le projet. Seul le texte de l'image part vers ce service."""
        import base64
        prompt = str(a.get("prompt", "")).strip()
        if not 5 <= len(prompt) <= 400:
            raise ValueError("prompt de 5 à 400 caractères")
        chemin = str(a.get("chemin", ""))
        if not chemin.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            raise ValueError("le chemin doit finir par .png, .jpg, .jpeg ou .webp")
        if self.nb_images >= 12:
            raise ValueError("12 images par demande au plus")
        p = self._chemin(chemin)
        if self._generateur is None:
            from module.image_generator import generer_image_ia
            self._generateur = generer_image_ia
        uri = await asyncio.to_thread(self._generateur, prompt)
        m = re.match(r"^data:image/(?:png|jpeg|webp);base64,(.+)$", uri or "", re.S)
        if not m:
            return "Impossible : génération d'image indisponible. Dessine l'illustration en SVG ou en CSS, ou retire l'image : jamais d'image vide."
        octets = self._recompresser(base64.b64decode(m.group(1)), chemin)
        if len(octets) > 4_000_000:
            return "Impossible : image trop lourde."
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(octets)
        self.nb_images += 1
        self.tests_ok = self.essai_ok = False
        return f"Image écrite : {chemin} ({len(octets) // 1024} Ko)."

    @staticmethod
    def _recompresser(octets: bytes, chemin: str) -> bytes:
        """Redimensionne à 1600 px au plus et recompresse (JPEG 82, WebP 80, PNG optimisé) : une page légère. Sans Pillow ou si l'image est illisible : octets d'origine."""
        try:
            import io

            from PIL import Image
            img = Image.open(io.BytesIO(octets))
            img.thumbnail((1600, 1600))
            sortie = io.BytesIO()
            bas = chemin.lower()
            if bas.endswith((".jpg", ".jpeg")):
                img.convert("RGB").save(sortie, "JPEG", quality=82, optimize=True, progressive=True)
            elif bas.endswith(".webp"):
                img.save(sortie, "WEBP", quality=80)
            else:
                img.save(sortie, "PNG", optimize=True)
            neuf = sortie.getvalue()
            return neuf if neuf and len(neuf) <= len(octets) else octets
        except Exception:  # noqa: BLE001
            return octets

    async def _o_essai_site(self, a: dict) -> str:
        """Essai du site dans un vrai navigateur à 1280, 768 et 390 px. Démarre l'aperçu statique s'il le faut."""
        if not os.path.exists(os.path.join(self.dossier, "index.html")):
            return "Aucun index.html dans le projet : crée-le d'abord."
        if not self.apercu or self.apercu.get("type") != "site":
            r = await self._o_apercu({"type": "site"})
            if not self.apercu:
                return r
        if self._essayeur is None:
            from module.studio_essai import essayer_site
            self._essayeur = essayer_site
        try:
            problemes = await asyncio.to_thread(self._essayeur, self.apercu["url"])
        except Exception as e:  # noqa: BLE001
            self.essai_indisponible = True
            return f"Impossible : l'essai navigateur est indisponible ({type(e).__name__}). Vérifie à la main avec capture_apercu à 1280, 768 et 390 de large."
        self.essai_ok = not problemes
        if not problemes:
            return "Essai navigateur propre : pas d'erreur JavaScript, de ressource en échec, de débordement, de contraste insuffisant ; focus visible, menu mobile et pages liées vérifiés."
        return f"{len(problemes)} problème(s) trouvé(s) par l'essai navigateur :\n- " + "\n- ".join(problemes)

    async def _o_chercher_doc(self, a: dict) -> str:
        requete = str(a.get("requete", "")).strip()[:200]
        if not requete:
            raise ValueError("requête vide")
        from module.recherche_web import resume_recherche_web
        return (await asyncio.to_thread(resume_recherche_web, requete))[:2000]

    # ── qualité : tests exigés, contrôle de syntaxe, CI ──────────────────────────
    def _fichiers(self) -> list:
        sortie = []
        for dossier, sous, fichiers in os.walk(self.dossier):
            sous[:] = [s for s in sous if s not in _EXCLUS and s != ".github"]
            sortie += [os.path.relpath(os.path.join(dossier, f), self.dossier).replace(os.sep, "/") for f in fichiers]
        return sortie

    @staticmethod
    def _est_test(chemin: str) -> bool:
        nom = chemin.rsplit("/", 1)[-1]
        return bool(re.fullmatch(r"test_.*\.py|.*_test\.py|.*\.(?:test|spec)\.[cm]?[jt]sx?", nom))

    def a_des_tests(self) -> bool:
        if any(self._est_test(f) for f in self._fichiers()):
            return True
        try:
            with open(os.path.join(self.dossier, "package.json"), encoding="utf-8") as f:
                script = (json.load(f).get("scripts") or {}).get("test", "")
            return bool(script) and "no test specified" not in script
        except (OSError, ValueError, AttributeError):
            return False

    def exige_tests(self) -> bool:
        """Tout projet qui contient de la logique (Python, JavaScript) doit avoir des tests ; un site de pages statiques non."""
        return any(f.endswith((".py", ".js", ".mjs", ".cjs", ".ts")) and not self._est_test(f) for f in self._fichiers())

    def langage(self) -> "str | None":
        f = self._fichiers()
        if "package.json" in f:
            return "node"
        return "python" if any(x.endswith(".py") for x in f) else None

    def _commande_controle(self) -> "str | None":
        if not any(x.endswith(".py") for x in self._fichiers()):
            return None
        if os.path.isdir(os.path.join(self.dossier, ".deps", "ruff")):
            return "python -m ruff check ."
        return 'python -m compileall -q -x "(\\.deps|node_modules|\\.versions)" .'

    def refus_de_terminer(self) -> "str | None":
        """Raison pour laquelle `terminer` est refusé, ou None."""
        if self.exige_tests() and not self.a_des_tests():
            return "le projet contient de la logique mais aucun test : écris au moins un test (tests/test_*.py ou script npm test) avant de terminer"
        try:
            with open(os.path.join(self.dossier, "README.md"), encoding="utf-8") as f:
                if "À compléter" in f.read():
                    return "le README.md contient encore « À compléter » : décris le but, l'utilisation et les tests du projet"
        except OSError:
            pass
        if os.path.exists(os.path.join(self.dossier, "index.html")):
            from module.studio_site import verifier_site
            p = verifier_site(self.dossier)
            if p:
                return f"le site n'est pas fini ({len(p)} problème(s), lance `verifier_site`) : " + " ; ".join(p[:4])
            if not self.essai_indisponible and not self.essai_ok:
                return "le site n'a pas passé l'essai navigateur depuis sa dernière modification : lance `essai_site` et corrige ses problèmes"
        peut_tester = (self.ctx_docker() == "pret" and self.executeur is not None) or (self.hote is not None and self.langage() == "python")
        if self.a_des_tests() and peut_tester and not self.tests_ok:
            return "les tests n'ont pas passé depuis la dernière modification : lance `tester` et corrige jusqu'à ce qu'ils passent"
        return None

    def bilan(self) -> str:
        if not self.a_des_tests():
            tests = "Tests : aucun." if self.exige_tests() else "Tests : sans objet (pages statiques)."
        elif self.tests_ok:
            tests = "Tests : réussis."
        elif self.tests_lances:
            tests = "Tests : échec au dernier essai."
        else:
            tests = "Tests : écrits mais non exécutés (Docker indisponible)." if self.ctx_docker() != "pret" else "Tests : écrits mais non exécutés."
        txt = tests + (" CI GitHub écrite (non exécutée)." if self.ci_ecrite else "")
        if os.path.exists(os.path.join(self.dossier, "index.html")):
            txt += " Essai navigateur : " + ("indisponible (non vérifié)." if self.essai_indisponible else "propre." if self.essai_ok else "non fait.")
            if os.path.exists(os.path.join(self.dossier, "DESIGN.md")):
                txt += " Hypothèses et contenus à fournir (logo, photos, textes) : voir DESIGN.md."
        if any("mentions" in os.path.basename(f).lower() for f in self._fichiers()):
            from module.studio_site import a_renseigner
            champs = a_renseigner(self.dossier)
            txt += (f" À renseigner par vous : {len(champs)} champ(s) ({' ; '.join(champs[:5])})." if champs else "") + " Les pages légales sont des modèles, pas un avis juridique : à faire relire."
        return txt

    def finaliser(self) -> str:
        """Fin de tâche : fichier de CI GitHub s'il manque, version figée des changements restants. Rend le bilan à ajouter au compte rendu."""
        from module.studio_gabarit import ci_yaml
        try:
            lang = self.langage()
            contenu = ci_yaml(lang) if lang and self.a_des_tests() else None
            chemin = os.path.join(self.dossier, ".github", "workflows", "ci.yml")
            if contenu and not os.path.exists(chemin):
                os.makedirs(os.path.dirname(chemin), exist_ok=True)
                with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                    f.write(contenu)
                self.ci_ecrite = True
            if self.projets.modifie(self.projet):
                self.projets.figer(self.projet, "fin de tâche")
        except Exception as _exc_silencieuse:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter("module/studio_outils.py:500", _exc_silencieuse)
        return self.bilan()

    # ── versions ─────────────────────────────────────────────────────────────────
    async def _o_figer_version(self, a: dict) -> str:
        if not a.get("force") and self.ctx_docker() == "pret" and self.executeur is not None:
            commande = self._commande_controle()
            if commande:
                res = await asyncio.to_thread(self.executeur.executer, self.dossier, commande, False, 60)
                if res.code != 0:
                    return "Refusé : le contrôle de syntaxe échoue (corrige, ou force=true pour figer un travail en cours) :\n" + res.sortie[-800:]
        v = self.projets.figer(self.projet, str(a.get("message", "version"))[:200])
        return "Rien à figer : aucun changement." if v == "rien" else f"Version figée : {v}."

    def _o_versions(self, a: dict) -> str:
        v = self.projets.versions(self.projet)[:20]
        return "\n".join(f"{x['id']}  {x['date'][:19]}  {x['message']}" for x in v) or "Aucune version."

    def _o_revenir(self, a: dict) -> str:
        self.projets.revenir(self.projet, str(a.get("version", "")))
        return f"Projet ramené à la version {a['version']}."

    def _o_comparer(self, a: dict) -> str:
        return self.projets.comparer(self.projet, str(a.get("a", "")), str(a.get("b", "")))

    def _o_supprimer_projet(self, a: dict) -> str:
        self.projets.supprimer(self.projet)
        return "Projet supprimé définitivement."
