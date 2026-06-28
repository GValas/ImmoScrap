# ImmoScrap

Batch horaire qui récupère des annonces immobilières (cible : **SeLoger**), les filtre sur
des critères structurés (région, type, prix, pièces) puis évalue des **critères qualitatifs
en texte libre** (« calme, lumineux, jardin sans vis-à-vis… ») à l'aide d'un **LLM local
(Ollama)**, et notifie les nouvelles annonces correspondantes.

> ⚠️ **Avertissement légal / CGU.** Les CGU de SeLoger **interdisent le scraping
> automatisé**. SeLoger est par ailleurs protégé par **DataDome** (anti-bot avancé) : la
> récupération est techniquement **fragile et non garantie dans le temps**. Ce projet est
> destiné à un **usage personnel, à faible volume**, avec un débit faible et « humain ».
> Vous êtes responsable de l'usage que vous en faites. L'architecture isole tout le code
> spécifique à SeLoger (`fetch/url_builder.py`, `parse/seloger.py`) afin de pouvoir pointer
> facilement vers une source autorisée ou une API officielle.

## Architecture

Pipeline modulaire, tout derrière des interfaces (le backend de fetch surtout) :

```
cron → pipeline.run() pour chaque profil :
  url_builder → fetcher → parser(__NEXT_DATA__) → filtre structuré
            → upsert/dedup (NEW/CHANGED/UNCHANGED) → matcher LLM (new/changed only) → notifier
```

| Couche | Fichier | Rôle |
|---|---|---|
| Fetch | `fetch/base.py`, `fetch/{fake,playwright_stealth}.py`, `fetch/factory.py` | Récupération, backend interchangeable (`fake`/`playwright`/`scrapfly`) |
| Parse | `parse/seloger.py` | Extraction du JSON Next.js `__NEXT_DATA__` |
| Filtre | `filters.py` | Filtrage structuré local (gratuit) |
| Storage | `storage/sqlite_store.py` | Persistance + dedup (SQLite) |
| Match | `match/ollama_matcher.py` | Scoring qualitatif via Ollama |
| Notify | `notify/{console,email_smtp}.py` | Alertes |
| Orchestration | `pipeline.py`, `cli.py` | Run de bout en bout |

## Installation

```bash
uv venv && uv pip install -e ".[dev]"        # base + outils de test
# Backends / fonctionnalités optionnels :
uv pip install -e ".[playwright]" && playwright install chromium   # fetch auto-hébergé
uv pip install -e ".[llm]"                    # matching Ollama (+ vision)
uv pip install -e ".[scheduler]"              # planification in-process (APScheduler)
uv pip install -e ".[notify]"                 # notifications apprise (Telegram/Discord/…)
uv pip install -e ".[http]"                   # backend ScrapFly + téléchargement photos
```

## Utilisation

```bash
# Phase 0 — hors-ligne (backend "fake", sert la fixture de test) :
immoscrap init-db
immoscrap run-once                 # sans LLM
immoscrap list-listings

# Phase 1 — fetch réel (configurer fetch_backend: playwright + IMMOSCRAP_PROXY_URL) :
immoscrap test-fetch "https://www.seloger.com/list.htm?..."

# Phase 2 — avec matching LLM (Ollama lancé, modèle pull) :
immoscrap run-once --llm

# Phase 3 — planification in-process (alternative au cron) :
immoscrap schedule                 # boucle selon schedule_cron
```

Configuration : `config/settings.yaml` (global) et `config/searches.yaml` (profils de
recherche). Secrets via `.env` (voir `.env.example`). **Précédence** : variables
d'environnement `IMMOSCRAP_*` > `.env` > `settings.yaml` > valeurs par défaut.

Choix du backend de fetch via `fetch_backend` (`fake` | `playwright` | `scrapfly`).
Notifications via `notify_channels` par profil (`console` | `email` | `apprise`).
Vision (photos) via `use_vision: true` dans un profil.

## Planification horaire (Phase 3)

Deux options :

- **Cron système** (recommandé, plus résilient) : voir `deploy/crontab.example`.
- **In-process** : `immoscrap schedule` (nécessite `apscheduler`).

```cron
0 * * * * cd /chemin/ImmoScrap && /chemin/.venv/bin/immoscrap run-once --llm >> data/run.log 2>&1
```

## ⚠️ Calibration live requise (Phase 1)

Le code de récupération est complet mais deux éléments **spécifiques à SeLoger doivent
être calibrés contre le site réel**, dans un environnement disposant d'un accès réseau à
SeLoger **et d'un proxy résidentiel/mobile** :

- `fetch/url_builder.py` : schéma d'URL et identifiants de lieu (« places ») SeLoger.
- `parse/seloger.py` : forme exacte du JSON `__NEXT_DATA__` (le parser est tolérant mais
  les alias de champs sont à confirmer).

Le parser est développé/testé hors-ligne sur `tests/fixtures/seloger_search.html`, qui
reproduit une forme plausible du payload. Remplacer cette fixture par une vraie page
sauvegardée permet d'ajuster les alias sans accès live.

## Tests

```bash
uv run pytest            # tout est hors-ligne (fixture + Ollama simulé)
```

## Feuille de route

- **Phase 0** ✅ squelette, interfaces, parser sur fixture, dedup, run hors-ligne.
- **Phase 1** ✅ backend Playwright furtif (comportement humain, proxy, chemin Chromium).
  ⚠️ Calibrage `url_builder`/parser sur le site réel **à faire en accès live** (voir ci-dessus).
- **Phase 2** ✅ matching Ollama (scoring déterministe, JSON validé, seuil).
- **Phase 3** ✅ planification cron + in-process (APScheduler), notifications email.
- **Phase 4** ✅ multi-profils, isolation d'erreurs, détection anti-bot, retries/backoff.
- **Phase 5** ✅ vision (photos), canaux additionnels (apprise), backend ScrapFly en option.

> Note : l'implémentation a été validée **hors-ligne** (19 tests). La récupération live
> SeLoger n'a pas pu être testée dans l'environnement de développement (politique réseau
> bloquant `seloger.com`, et pas de proxy résidentiel) ; le wiring Playwright a néanmoins
> été vérifié (lancement navigateur + navigation + application du proxy).
