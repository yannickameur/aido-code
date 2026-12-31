# Créer et préparer un projet AIDO

## 1. Créer le dépôt

Installez AIDO Code et son moteur compatible (voir le « Quick start » de README.md), puis préparez l'identité Git du poste.

```bash
aido version
aido init . mon-projet
cd mon-projet
export AIDO_LANG=fr
```

`init` crée un dépôt Git local sur `main` avec un premier commit. Le dossier cible doit être absent ou vide. Aucun dépôt distant n'est nécessaire. `--lang` ou `AIDO_LANG` choisit la langue des libellés de progression, pour `aido run` comme pour le terminal interactif ; sans l'un ni l'autre, la commande directe reste en anglais. Les codes d'événement et les sorties brutes des outils restent inchangés.

Pour un projet Flutter, passez `--flutter` à `init` : avant le premier commit, `.gitignore` reçoit, en plus des règles génériques (`.ralph/`, `.env`, `.env.*`), les règles racine `/build/`, `/.dart_tool/`, `/.idea/`, `*.iml` et `/.flutter-plugins-dependencies`. Les sources (`lib/`), les tests (`test/`), les ressources et `pubspec.lock` restent suivis par Git.

```bash
aido init --flutter . mon-projet-flutter
```

`init` génère également le dossier `resources/` avec :
- `resources/README.md` — stub (Git ne suit pas les dossiers vides).
- `resources/readiness.yaml` — enregistrement de préparation versionné (schéma 1). C'est le contrat d'opt-in au pré-vol de lancement : langue attendue (optionnelle, commentée par défaut) et exigences de relecture visuelle pour les projets d'interface. Les commandes de QA se déclarent dans `### QA` de `ROADMAP.md`, où `init` place un exemple à adapter. Un projet d'interface distingue les exigences UI (`visual_review.required: true` avec références, relecteur manuel et preuve) des projets ordinaires (`required: false`).

## 2. Décrire le premier lot

| Fichier | À renseigner |
| --- | --- |
| `README.md` | Le besoin, les utilisateurs et les contraintes du projet. |
| `aido.yaml` | L'identité du projet, le répertoire de travail, la roadmap, le dossier de références et la première consigne. Aucun worker, fournisseur, modèle ou secret n'y appartient. |
| `ROADMAP.md` | Un jalon, des tâches avec dépendances et compétences, des critères d'acceptation et les commandes de QA. Gardez `Status: DRAFT` pendant la préparation ; adaptez la commande de l'exemple `### QA`. |
| `resources/` | Spécifications et références réellement nécessaires (maquettes pour un lot d'interface). Seules les entrées déclarées en `## Sources` sont normatives. |

[Voir le format du manifeste et de la roadmap](PROJECT_CONTRACT.md). Gardez les références dans le dépôt, sans secrets ni chemins propres à un poste. Ignorez les sorties de compilation, caches et fichiers locaux avant de les ajouter à Git.

**Consignes de rôle (recette ciblée, revue indépendante).** `aido init` ne les crée pas, et un lot qui ne déclare rien n'en reçoit aucune. Pour en bénéficier sur les nouveaux lots :

1. écrivez à la racine un `AGENTS.md` propre au projet ;
2. copiez depuis le dépôt du moteur `resources/roles/dev/AGENTS.md` et `review/AGENTS.md`, plus `ux/` et `ui/` pour un lot d'interface, aux mêmes chemins ;
3. committez-les sur `main`, hors d'un lot en cours ;
4. ajoutez `Instruction scope: backend` ou `frontend` sous `Capabilities:` de chaque nouvelle tâche.

Un guide requis absent arrête le lot avant tout lancement. Les lots existants n'ont rien à migrer.

**Lot d'écran : maquettes comparées par le relecteur.** Une maquette n'est ni découverte ni ouverte automatiquement. Versionnez les références approuvées, déclarez-les en `## Sources`, et listez dans chaque tâche d'écran les fichiers et les états à comparer :

```markdown
#### wi-accueil — Écran d'accueil

Dependencies: none
Capabilities: development
Instruction scope: frontend

Acceptance criteria:

- Maquettes approuvées : `resources/mockups/accueil.png` (états rempli, vide, erreur).
- DEV B ouvre chaque maquette des écrans touchés et donne un verdict par écran : conforme, écart accepté (lequel, et ce qui l'autorise) ou bloquant. Aucun écart bloquant n'est laissé sans correction.
```

Le guide `review/AGENTS.md` du moteur demande la même chose : recopiez sa version à jour avant le prochain lot d'écran. Le moteur ne contrôle pas lui-même ce verdict : lisez-le dans le compte rendu de la revue avant d'accepter l'écran. Aucune archive de captures n'est demandée.

**Cadence des tests.** Une commande `### QA` sans `Stage:` se joue avant chaque fusion. `Stage: post_merge` la joue une fois sur `main` après la fusion, `Stage: release` seulement à la release (`aido release`). Voir le [contrat, section 3.3](PROJECT_CONTRACT.md).

## 3. Vérifier les moyens d'exécution

```bash
aido status
```

Affiche les workers configurés sans contacter les fournisseurs. Leur configuration appartient à AIDO, pas au dépôt du projet. Déclarez les compétences du lot dans la roadmap ; AIDO choisit les workers. N'inscrivez aucun nom de worker, fournisseur ou modèle dans le manifeste.

**Compétence vs preuve** : déclarer `Capabilities: development` dans une tâche de la roadmap dit ce que la tâche exige, ce n'est pas la preuve qu'un worker capable est disponible. `aido status` liste les workers et leurs capacités ; c'est le registre global d'AIDO qui détermine l'éligibilité réelle, jamais le manifeste du projet.

Pour un lot d'interface, vérifiez qu'un développeur et un relecteur indépendant peuvent ouvrir les bonnes maquettes. Définissez qui compare la capture issue du commit livré à chaque référence, dans les tailles retenues, et quels écarts bloquent l'acceptation. La suite de tests peut être verte alors qu'un écran ne respecte pas sa maquette : consignez un verdict visuel séparé. Ce contrôle n'est pas garanti par `aido validate`.

## 4. Valider puis lancer

**Validation locale vs acceptation produit** : `aido validate` vérifie la structure du manifeste, de la roadmap et des ressources, et que le registre de workers d'AIDO se résout — sans appel de fournisseur. C'est une vérification de syntaxe et de préparation locale. L'acceptation produit (le lot fonctionne réellement, QA passée, relecture effectuée, fusion gouvernée) relève du moteur via `aido run`, et seulement quand le jalon est `APPROVED`.

Passez le jalon à `APPROVED` une fois les références, les critères et les moyens de validation prêts et approuvés.

```bash
aido validate
git status --short
git add README.md ROADMAP.md aido.yaml resources/ .gitignore
git commit -m "Définir le premier lot"
aido --lang fr
```

Dans le terminal AIDO, saisissez `/run`. Ne lancez que si `aido validate` affiche **APPROVED** et **Executable**. Un jalon `DRAFT` peut afficher `VALID` tout en restant non exécutable.

## 5. Échecs courants

| Symptôme | Cause probable | Remède |
| --- | --- | --- |
| `aido validate` échoue : « not ready to launch » | Enregistrement de préparation présent mais bloquant (langue incohérente, référence manquante, pas de worker de relecture distinct, relecture visuelle requise sans relecteur/preuve) | Corrigez la cause indiquée dans `resources/readiness.yaml` ou relancez avec `--lang <attendu>` |
| `aido run` refuse : jalon `DRAFT` | Le jalon courant n'est pas `APPROVED` | Passez `Status: APPROVED` dans `ROADMAP.md`, validez, recommittez |
| Aucun worker avec la capacité requise | Le registre global d'AIDO ne déclare aucun worker éligible | Configurez un worker avec la capacité dans `$XDG_CONFIG_HOME/aido/workers.yaml` |
| Référence déclarée introuvable | Une entrée de `## Sources` ou de `visual_review.references` pointe vers un fichier absent | Ajoutez le fichier au projet ou corrigez le chemin |
| Profil Flutter : fichiers générés déjà suivis | `aido validate` ou `aido run` signale des fichiers générés Flutter (`build/`, `.dart_tool/`, `.idea/`, `*.iml`, `.flutter-plugins-dependencies`) déjà dans l'index | Retirez-les de l'index sans les supprimer localement : `git rm --cached <chemin>`, puis recommittez. Aucun fichier n'est retiré automatiquement. Tant que le conflit persiste, aucun départ worker n'a lieu. |

## 6. Reprendre un lot fusionné à la main

Exemple fictif : le lot `wi-1` a réussi la QA, mais `main` a reçu un commit entre-temps. `aido run` s'arrête :

```text
Error: delivery blocked by git governance: ... base branch has diverged from the work branch (not fast-forwardable).
```

Après relecture, vous fusionnez vous-même la branche. AIDO ne le reconnaît pas tout seul :

```bash
git switch main
git merge --no-ff work/wi-1
aido reconcile wi-1 --dry-run      # prévol : aucune écriture
```

Le prévol répond `ready`, `already_integrated`, un refus motivé, ou `requalification_required` (code de sortie 3).

- `ready` : `aido reconcile wi-1 --reason "fusion manuelle après relecture"`.
- `requalification_required` : `main` contient autre chose que ce que la QA a évalué. Relisez les fichiers listés, puis lancez `aido reconcile wi-1 --requalify-with-merged-checks --reason "..."`. La QA est rejouée sur `main`, sans worker. Les commandes et scripts de contrôle **de `main`** font alors foi : un contrôle affaibli passerait.
- La nouvelle QA échoue : le lot reste bloqué. Corrigez `main` par un commit, puis recommencez.
- Refus « changes of the candidate are missing » : la fusion a perdu une partie du travail (`merge -s ours`, revert). Rétablissez-la sur `main`.

Contrôle : `aido status` doit afficher le lot `completed`, et `git tag -l 'feature/wi-1/done'` doit montrer le tag.

`aido reconcile` ne modifie ni les branches ni l'historique et n'a pas de commande d'annulation. Pour revenir sur le changement lui-même, faites un `git revert` ordinaire sur `main`. Le détail des conditions est dans le guide Git du moteur (`docs/GIT_GOVERNANCE.md`).

### Reprendre un lot échoué

AIDO arrêté, rouvrez le lot : le prochain `aido run` repart du travail déjà commité. Cela vaut aussi pour un lot resté `running` après une exécution refusée par AIDO.

```bash
aido reopen wi-1 --reason "panne du worker, code relu"
```

Si une nouvelle règle produit oblige à modifier un test protégé, la QA refuse ce changement tant que vous ne l'avez pas approuvé. Lisez d'abord le diff affiché par le prévol :

```bash
aido approve-test-change wi-1 --file test/droits_test.py --commit <sha complet> --dry-run
aido approve-test-change wi-1 --file test/droits_test.py --commit <sha complet> --reason "nouvelle règle X"
```

L'approbation vaut pour ce lot, ce fichier et ce contenu exact. Toute autre modification reste refusée.

### Abandonner un lot

Un lot livré ou abandonné hors d'AIDO reste ouvert : le prochain `aido run` le reprendrait avec un nouveau worker. Passer le jalon en `DRAFT` ne ferme pas l'enregistrement. Annulez-le, AIDO arrêté :

```bash
aido cancel wi-1 --dry-run                               # prévol : aucune écriture
aido cancel wi-1 --reason "livré par un autre moyen"
```

Le lot passe `cancelled`, définitivement. Les exécutions restées ouvertes sont notées `interrupted`. Aucune branche ni aucun commit n'est modifié. Un lot terminé est refusé ; annulez d'abord les lots qui dépendent de celui visé. Retirez-le ensuite de la ROADMAP ou changez de jalon.

Ne changez ni le statut d'une tâche ni les journaux à la main. Si AIDO signale un blocage, corrigez la cause indiquée avant de relancer.
