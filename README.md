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
# Backends optionnels :
uv pip install -e ".[playwright]" && playwright install chromium   # fetch réel
uv pip install -e ".[llm]"                    # matching Ollama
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
```

Configuration : `config/settings.yaml` (global) et `config/searches.yaml` (profils de
recherche). Secrets via `.env` (voir `.env.example`).

## Planification horaire (Phase 3)

Entrée cron :

```cron
0 * * * * cd /chemin/ImmoScrap && /chemin/.venv/bin/immoscrap run-once --llm >> data/run.log 2>&1
```

## Tests

```bash
uv run pytest            # tout est hors-ligne (fixture + Ollama simulé)
```

## Feuille de route

- **Phase 0** ✅ squelette, interfaces, parser sur fixture, dedup, run hors-ligne.
- **Phase 1** backend Playwright furtif + proxies, calibrage `url_builder`/parser sur le site réel.
- **Phase 2** matching Ollama (réglage du seuil).
- **Phase 3** cron horaire + notifications email.
- **Phase 4** multi-profils, résilience anti-bot, retries/backoff.
- **Phase 5** vision (photos), canaux additionnels, backend commercial en option.
