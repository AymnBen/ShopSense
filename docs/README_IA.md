# ShopSense · Partie 2 — Assistant IA et recherche documentaire

**Reda Mataich** ([reda777mataich](https://github.com/reda777mataich)) · Université Mundiapolis · 3ACINFO · Applications avancées de l’IA

L’assistant répond à des questions sur les produits, les commandes et le service après-vente. Il cite les guides de la boutique et interroge le serveur MCP pour obtenir les données actuelles. Le mode local permet de faire la démonstration sans clé et sans interface React. Un modèle de langage compatible avec les appels d’outils peut aussi être activé.

## 1. Installer sur Windows

Utiliser PowerShell, Git et Python 3.12 64 bits. Dans un dossier de travail, récupérer la partie 1 puis créer la branche de Reda.

```powershell
git clone https://github.com/AymnBen/ShopSense.git
Set-Location ShopSense
git switch -c feature/ia-rag
```

Si le dépôt est déjà cloné, ouvrir sa racine et vérifier `git status`. Avec un espace de travail propre, passer sur `main`, exécuter `git pull --ff-only` puis créer la branche. Si elle existe localement, utiliser `git switch feature/ia-rag`.

Extraire **le contenu de l’archive à la racine**. Les dossiers `ai`, `corpus` et `backend` doivent se trouver au même niveau. Le dossier `tests` accueille un fichier supplémentaire. Conserver tous les fichiers existants du backend.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tools/demo_ia.py
```

Le fichier des dépendances IA inclut celui du backend. Les 25 tests de la partie 2 et les 9 tests de la partie 1 utilisent des bases temporaires. Pour vérifier uniquement la partie de Reda, ajouter `tests/test_ai_rag.py` après `-q`. La démo crée sa propre base, affiche les sources et les appels MCP, puis refuse le devis. Elle fonctionne sans serveur déjà lancé.

## 2. Comprendre le code

| Fichier | Rôle |
|---|---|
| `ai/agent.py` | Analyse la question et le contexte, sélectionne les sources et outils, compare des produits et prépare des propositions. |
| `ai/planner.py` | Définit trois modèles de prompts et valide les appels structurés avec Pydantic. |
| `ai/rag.py` | Nettoie les documents, les découpe par section, crée les vecteurs et recherche les passages dans FAISS. |
| `ai/client.py` | Adapte à LangChain les schémas découverts par le client MCP de la partie 1. |
| `corpus/` | Contient 13 documents fictifs en Markdown et texte brut, soit 17 sections au départ. |
| `tests/test_ai_rag.py` | Vérifie la recherche, la mémoire, le catalogue, les opérations et la gestion des erreurs. |
| `tools/demo_ia.py` | Exécute un dialogue reproductible sur des données temporaires. |
| `tools/verify_model.py` | Vérifie les trois appels structurés auprès du modèle configuré. |

### Comment la recherche fonctionne

Au démarrage, le backend importe les nouvelles fiches dans SQLite. Les fichiers suivent le format `Type_Catégorie_Référence` avec `global` pour une règle générale. Chaque titre délimite une section. Les exclusions restent avec la clause principale. Les métadonnées conservent le nom, la catégorie, la référence éventuelle, la date, le type et la section.

Le module enrichit les textes avec des synonymes, calcule une représentation TF-IDF sur les mots et les paires de mots, puis applique une SVD tronquée. Ces vecteurs latents sont calculés sur le corpus local. FAISS compare les vecteurs normalisés par produit scalaire. Une recherche libre exige un score d’au moins 0,38 et un terme pertinent commun. Pour des questions métier reconnues, le routeur peut imposer une clause de confiance comme R1. Une réponse documentaire reprend l’extrait choisi et sa source. Les reformulations éloignées du vocabulaire du corpus restent une limite.

L’index et les métadonnées se trouvent par défaut dans `data/`. Le démarrage reconstruit l’index. Le backend importe une seule fois chaque nom de fichier. Pour le test d’ajout, choisir un nouveau nom. Une réindexation relit les documents en base.

### Comment le dialogue fonctionne

FastAPI authentifie le client et charge le contexte de son fil. Un `RunnableLambda` LangChain orchestre la recherche et les outils. Le client MCP du backend lance le serveur en mode stdio et découvre les schémas. L’adaptateur les expose sous forme de `StructuredTool`. Les prix, les disponibilités et les commandes proviennent de SQLite.

Les outils de lecture sont `rechercher_produits`, `consulter_commandes` et `calculer_panier`. Une demande de création, d’annulation ou de retour produit une proposition. L’utilisateur doit confirmer son identifiant via `POST /api/confirm/{key}` pour que le backend appelle `enregistrer_operation`. Les confirmations sont liées au compte et utilisables une seule fois.

## 3. Démontrer le fonctionnement avec Swagger

Depuis la racine, démarrer l’application.

```powershell
.\.venv\Scripts\python.exe run.py
```

1. Ouvrir [la page de santé](http://127.0.0.1:8000/api/health). Vérifier `"ai": true`. Le champ `frontend` peut être faux avant la partie 3.
2. Dans [Swagger](http://127.0.0.1:8000/docs), exécuter `POST /api/login` avec le compte fictif ci-dessous.

   ```json
   {"email":"sara@shop.test","password":"DemoShop!27"}
   ```

3. Dans **Authorize**, coller uniquement la valeur de `token`, sans guillemets et sans le mot Bearer. Garder le jeton privé.
4. Dans `POST /api/chat`, cliquer sur **Try it out** et remplacer le corps entier.

   ```json
   {"question":"Je cherche un portable pour programmer, léger, à moins de 8 000 MAD, avec mon code CAMPUS10."}
   ```

5. Avec les données initiales et en mode local, vérifier la source P1, les trois propositions, les appels `rechercher_produits` et `calculer_panier`, puis le total de **6 540 MAD**. Le PC-01 coûte 7 200 MAD, la remise est de 720 MAD et la livraison de 60 MAD.
6. Pour refuser le devis, envoyer `{"question":"non","thread":"ID_DU_FIL"}` en remplaçant `ID_DU_FIL` par le champ `thread` reçu. Pour une nouvelle conversation, omettre `thread`.

| Essai | Résultat à observer |
|---|---|
| Quel est le délai pour retourner un article déjà ouvert ? | Clause R1, délai de 14 jours et conditions. |
| Montre-moi les smartphones en stock à moins de 3 000 MAD. | Produits disponibles sous le plafond. |
| Et en moins cher ? | Avec le même `thread`, smartphones moins chers que le premier choix précédent. |
| Où en est ma commande CMD-2045 ? | Appel de consultation des commandes du compte de Sara. |
| Ce modèle sera-t-il soldé le mois prochain ? | L’assistant indique que l’information manque. |

Pour tester l’ajout documentaire, déconnecter Sara via `POST /api/logout`, puis se connecter avec `service@shop.test` et le même mot de passe de démonstration. Dans **Authorize**, retirer l’ancien jeton avec **Logout** et saisir le nouveau. Importer un fichier UTF-8 nommé `voyage.md` par `POST /api/documents` avec le texte suivant.

```markdown
# Batterie en voyage
Réduisez la luminosité pour préserver la batterie en voyage.
```

L’import reconstruit l’index. Le compte service peut également lancer `POST /api/reindex`. Revenir au compte de Sara, demander « Comment préserver la batterie en voyage ? » puis vérifier le nom de la source. Terminer la session avec `POST /api/logout`.

## 4. Activer un modèle de langage

Par défaut, `LLM_MODEL` reste vide. Le dialogue utilise alors les règles locales, le RAG et MCP. Avec un serveur compatible avec les appels d’outils de type OpenAI, configurer les variables suivantes dans un fichier local `.env` à la racine. Remplacer la valeur de modèle par le nom exact du modèle disponible sur le serveur. L’URL donnée en exemple suppose un serveur local déjà lancé.

```dotenv
LLM_MODEL=nom-du-modele-installe
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=
```

Pour un service distant, utiliser son URL et une clé privée dans `.env`. Les questions, préférences, extraits ou candidats peuvent être transmis au fournisseur. Pour une démonstration, utiliser uniquement les données fictives. Ne jamais envoyer le fichier `.env` sur GitHub.

```powershell
.\.venv\Scripts\python.exe tools/verify_model.py
```

Vérifier que le script affiche « Trois appels typés vérifiés. » puis redémarrer l’API. Les trois tâches sont l’analyse du besoin, la sélection d’un produit et la sélection d’une clause après-vente. Le modèle sélectionne des données que l’application contrôle avant de les afficher. Si un appel échoue, le dialogue revient aux règles locales et l’indique dans `tools`. Le test automatisé de ce contrat emploie un serveur simulé. Il faut exécuter le script avec le modèle choisi pour valider son comportement réel.

## 5. Publier depuis le compte de Reda

Accepter l’invitation GitHub si nécessaire. Vérifier l’identité Git de Reda et le nom de sa branche. Relire les fichiers et exécuter les tests avant le commit.

```powershell
git branch --show-current
git config user.name
git config user.email
git status --short
git add ai corpus docs/README_IA.md requirements-ai.txt tests/test_ai_rag.py tools/demo_ia.py tools/verify_model.py
git diff --cached --stat
git diff --cached --check
git commit -m "feat: integrate LangChain assistant, FAISS retrieval and MCP tools"
git push -u origin feature/ia-rag
```

Ouvrir [la comparaison avec main](https://github.com/AymnBen/ShopSense/compare/main...feature/ia-rag) et créer la pull request. Après relecture et fusion, chaque membre peut mettre à jour sa branche principale avec `git switch main` puis `git pull --ff-only`.

## En cas de problème

| Symptôme | Vérification |
|---|---|
| `ai` vaut `false` ou le chat répond 503 au démarrage | Vérifier que `ai/agent.py` et `ai/rag.py` sont à côté du dossier backend, puis redémarrer le serveur. |
| Module Python introuvable | Installer `requirements-ai.txt` avec le même interpréteur de la venv qui exécute `run.py`. |
| Erreur 401 | Refaire la connexion puis actualiser **Authorize**. |
| Conversation inconnue | Omettre `thread` pour la première question et recopier ensuite l’identifiant du même compte. |
| Avertissement Pydantic sur `lifespan` dans les journaux MCP | Il a été observé pendant la démonstration. Vérifier les résultats du script et les traces des outils pour distinguer un avertissement d’un échec. |
