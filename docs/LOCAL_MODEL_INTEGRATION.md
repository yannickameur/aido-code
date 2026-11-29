# Intégration des LLM locaux — frontière AIDO Code (2026-11-29)

**Audit en cours, aucune recette Jarvis effectuée par cette documentation.**

Le moteur `ai-dev-orchestrator` est seul propriétaire du registre typé, de la découverte et des disponibilités Ollama, du choix de worker/profil, de Ralph/Codex, des budgets, des tentatives/reprises, des événements de progression et de la QA. AIDO Code conserve la résolution du fichier global `$XDG_CONFIG_HOME/aido/workers.yaml` puis sa transmission au moteur via `EngineClient`. Pas d'intelligence de routing supplémentaire dans le frontend.

Plan et constats : [audit moteur](https://github.com/yannickameur/ai-dev-orchestrator/blob/docs/local-model-benchmarks-audit/docs/LOCAL_MODEL_BENCHMARK_AUDIT.md) et [issue moteur #67](https://github.com/yannickameur/ai-dev-orchestrator/issues/67). [Issue AIDO #23](https://github.com/yannickameur/aido-code/issues/23) suit les modifications frontend.

## Modèles issus des benchmarks Jarvis V2/V3

- `gemma4:26b-a4b` : prioritaire pour DEV A (2/3 agentic V3), **pas encore testé dans AIDO/Ralph**.
- `qwen3.6:35b` : alternatif (0/3 V3) ; ne pas élever à rôle principal sans preuve.
- `qwen3.8:27b` : comparaison isolée (0/3 V3), jamais en 32K avant validation matérielle.
- Les autres modèles benchmarkés ne sont pas automatiquement éligibles à la production par seul débit de génération.

## Sécurité/architecture côté frontend

- Remplacer la référence historique `qwen3.5:9b` de `examples/bmax-workers.yaml` **après** que le moteur supporte la disponibilité par modèle et une vraie recette locale. Éviter de casser l'installation existante et le repli cloud.
- Ne jamais coder l'IP de Jarvis ni les noms de modèles dans la logique CLI ; le registre est opt-in, pas un override par projet.
- Pas de supposition `heartbeat = progrès`. Les événements de progression affichés doivent être publiés par la façade moteur et liés à des preuves, avec diagnostic d'erreur technique séparé de l'échec fonctionnel.
- `aido -p` conserve le contrat M4 des codes 0/1/2/3/130, stdout/stderr séparés, un seul ordre ; sans parsing JSON privé ni contournement du WorkItem Flow.
- CI Python **3.14 seulement** et intégralité des tests fonctionnels conservés.

## Dépendances M4

WI-M4-01 et WI-M4-02 sont annoncés COMPLETED selon les preuves BMAX. WI-M4-03 est `FAILED` après six DEV A, aucun verdict ni commit. Ne modifier aucun état persistant à la main. Après une recette réelle moteur + Gemma et Qwen, reprendre par `OrchestratorEngine.reopen_work_item` avec raison auditée, puis DEV A, DEV B distinct, QA sur SHA et merge. Aucune release ou redéploiement sans preuves.

## Livrable attendu de la mise en œuvre

| Élément | Attestation demandée |
|---|---|
| Version Ollama/Ralph/Python et endpoints | commandes BMAX datées, aucune modification du service HA-AI |
| Choix Gemma/Qwen | Worker/profil réellement sélectionné dans les events |
| Bascule sur stagnation | trace de l'agent initial, justification du changement, nouveau worker |
| Outils/JSON/context | traces autorisées non privées et verdict métier réel |
| Sécurité matériel | RAM libre >=6 Gio, un seul gros modèle chargé, aucune requête parallèle, batch 128/context 4096 |
| QA Git | commit, review indépendante, tests SHA-bound PASS, merge |
| Distribution | releases, venvs, rollback et réactivation testés |

Les résultats comparatifs seront ajoutés par une exécution réelle sur Jarvis, pas simulés.
