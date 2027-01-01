# ShopSense · Conseiller d’achat et suivi des commandes

**Université Mundiapolis · 3ACINFO · Applications avancées de l’intelligence artificielle · Sujet V3**<br>
Projet de fin de module encadré par le Pr. Habib Ayad

[Mini-rapport · 13 pages](docs/ShopSense_Rapport.pdf) · [Démonstration · 5 min 25 s](docs/ShopSense_Demo.mp4) · [34 tests réussis](docs/tests.txt) · [Guide IA](docs/README_IA.md) · [Guide React](frontend/README.md)

ShopSense aide un client à choisir un appareil, à comparer les modèles disponibles et à vérifier le coût livré. L’assistant cite les guides de la boutique et consulte les prix et stocks dans SQLite. Le client décide ensuite de confirmer ou de refuser la proposition. Les comptes, les commandes et les paiements sont fictifs.

![Accueil de Sara avec ses commandes, son panier et trois recommandations](docs/screens/accueil.png)

## Équipe

| Membre | Responsabilités | Code |
|---|---|---|
| [Aymen Benbouhia](https://github.com/AymnBen) | API, authentification, données et serveur MCP | [Backend](backend/) · [FastMCP](mcp_server/server.py) |
| [Reda Mataich](https://github.com/reda777mataich) | Agent LangChain, recherche documentaire et intégration des outils | [Agent](ai/) · [Corpus](corpus/) |
| [Hamza Kharbouch](https://github.com/Hamza-kh20) | Boutique React, comparateur, assistant et espaces de gestion | [Interface](frontend/src/) |

## Installation et lancement

Utiliser Git, Python **3.12 64 bits**, un navigateur récent et une connexion Internet pour installer les dépendances. La version compilée de React est fournie. Le mode local fonctionne sans clé d’API, sans modèle de langage externe et sans installation de Node.js.

### Windows · Invite de commandes

Pour une première installation, exécuter ces commandes depuis le dossier qui accueillera le projet.

```cmd
git clone https://github.com/AymnBen/ShopSense.git
cd ShopSense
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe run.py
```

Si le dépôt et son environnement sont déjà installés, ouvrir le dossier contenant `run.py` et exécuter uniquement la dernière commande.

### Linux et macOS

```bash
git clone https://github.com/AymnBen/ShopSense.git
cd ShopSense
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-ai.txt
.venv/bin/python -m pip check
.venv/bin/python run.py
```

Le fichier [requirements-ai.txt](requirements-ai.txt) inclut les dépendances du backend. Au démarrage, FastAPI crée les tables manquantes, initialise le jeu de données si nécessaire, importe le corpus et construit l’index FAISS. Le client Python lance le serveur MCP à la demande par le transport standard `stdio`. Un seul terminal suffit. Laisser le serveur actif pendant la visite et l’arrêter avec **Ctrl+C**.

| Adresse locale | À vérifier |
|---|---|
| [Boutique React](http://127.0.0.1:8000/) | Choisir un profil et cliquer sur **Se connecter**. |
| [État de l’application](http://127.0.0.1:8000/api/health) | Les champs `status`, `database`, `ai` et `frontend` doivent valoir respectivement `ok`, `sqlite`, `true` et `true`. |
| [Swagger](http://127.0.0.1:8000/docs) | Tester les routes REST et consulter leurs paramètres. |

### Comptes de démonstration

Le mot de passe commun est `DemoShop!27`. Le formulaire préremplit les identifiants du profil sélectionné. Utiliser uniquement ces comptes fictifs en local.

| Profil | Identifiant | Cas à essayer |
|---|---|---|
| Sara | `sara@shop.test` | Conseil d’achat, filtres, comparaison, suivi et annulation. |
| Hamza | `hamza@shop.test` | Retour du casque AU-01 de la commande CMD-2046. |
| Leïla | `leila@shop.test` | Annulation et recherche d’un produit de remplacement. |
| Catalogue | `catalogue@shop.test` | Modifier une fiche, un prix ou un stock avec confirmation. Gérer les promotions. |
| Service | `service@shop.test` | Gérer les livraisons, les retours, les documents et les comptes. Consulter le journal. |

La base initiale contient **50 produits** répartis dans cinq catégories, 10 clients, deux comptes de gestion, quatre codes promotionnels et 20 commandes. Les délais sont calculés à partir de la première initialisation.

## Démonstration guidée

La [vidéo sous-titrée](docs/ShopSense_Demo.mp4) montre l’application en mode local. Si GitHub ne lit pas le fichier MP4 dans le navigateur, choisir **Download raw file**. Les repères utiles sont l’import documentaire à **00:20**, la recherche à **01:37**, la recommandation avec achat à **02:10** et le retour à **04:07**.

### 1. Conseiller un client et calculer un devis

Avec **Sara**, ouvrir **Assistant** et choisir la demande suivante.

> Je cherche un portable pour programmer, léger, à moins de 8 000 MAD, avec mon code CAMPUS10.

Dans la base initiale, le guide P1 recommande au moins 16 Go de RAM, un SSD de 512 Go et un poids maximal de 1,5 kg. L’outil de recherche renvoie cinq ordinateurs disponibles dans le budget. Trois satisfont aussi les critères du guide. L’interface précise les atouts et les limites de chaque modèle.

![Guide P1, outils consultés et comparaison des trois ordinateurs](docs/screens/assistant.png)

| Calcul pour un Aster Air 14, référence PC-01 | Montant |
|---|---:|
| Prix catalogue | 7 200 MAD |
| Remise CAMPUS10 | −720 MAD |
| Livraison standard | +60 MAD |
| **Total simulé** | **6 540 MAD** |

Choisir **Vérifier et confirmer** pour relire le [récapitulatif](docs/screens/confirmation.png). **Refuser** abandonne le devis. **Confirmer** enregistre la commande simulée et fait passer le stock initial de quatre à trois unités. La commande apparaît dans [l’historique](docs/screens/commandes.png). Son annulation avant expédition restitue l’unité au stock.

### 2. Vérifier la mémoire et les limites de l’assistant

| Saisie | Comportement attendu |
|---|---|
| « Montre-moi les smartphones en stock à moins de 3 000 MAD. » puis « Et en moins cher ? » dans le même fil | La catégorie est conservée et la sélection devient moins chère. |
| « Quel est le délai pour retourner un article déjà ouvert ? » | La clause R1 indique le délai de 14 jours et les exclusions. |
| « Annule la commande CMD-2045. » avec Sara | La commande est déjà expédiée. L’assistant explique le refus et cite les règles applicables. |
| « Ce modèle sera-t-il soldé le mois prochain ? » | L’assistant signale que le corpus ne fournit pas cette information. |

### 3. Importer un document et traiter un retour

1. Enregistrer [demo.txt](docs/demo.txt) sur le poste. Avec **Service**, ouvrir **Documents** et importer ce fichier une seule fois. L’index initial passe de 17 à 18 fragments.
2. Avec **Sara**, demander « Comment préserver la batterie en voyage ? » puis déplier la source B1 pour vérifier le texte et le nom du fichier.
3. Avec **Hamza**, ouvrir **Commandes** et choisir **Retourner AU-01** si le délai est encore ouvert. Renseigner le motif et l’état, puis confirmer. Avec **Service**, accepter ou refuser la demande dans **Retours**.

![Index du service client après ajout de la fiche sur la batterie](docs/screens/documents.png)

Autres vues disponibles · [Catalogue filtré](docs/screens/catalogue.png) · [Comparateur](docs/screens/comparateur.png) · [Affichage mobile](docs/screens/mobile.png)

## Architecture

```mermaid
flowchart TD
    UI["React · boutique et gestion"] -->|HTTP| API["FastAPI · sessions et rôles"]
    API -->|Chat| AG["Agent LangChain"]
    API -->|Routes métier| DB[("SQLite")]
    AG --> RAG["Recherche documentaire FAISS"]
    AG -.-> LLM["Modèle facultatif"]
    AG -->|Lectures et devis| CLIENT["Client MCP"]
    API -->|Confirmation| CLIENT
    CLIENT -->|stdio| SERVER["Serveur FastMCP"]
    SERVER --> DB
```

Le [schéma SQL](backend/schema.sql) sépare les fiches du catalogue, les stocks et les prix conservés dans les lignes de commande. Les [règles métier](backend/business.py) recalculent le montant au moment de confirmer. Une proposition est liée au client, expire après 15 minutes et ne peut être utilisée qu’une fois.

### Recherche documentaire

```mermaid
flowchart TD
    A["13 documents TXT et Markdown"] --> B["Import dans SQLite"]
    B --> C["Découpage par thème ou clause"]
    C --> D["17 fragments initiaux et métadonnées"]
    D --> E["TF-IDF, SVD et normalisation"]
    E --> F[("Index FAISS")]
    Q["Question du client"] --> G["Projection dans le même espace"]
    G --> F
    F --> H["Sélection du passage et vérification"]
    H --> I["Extrait cité ou information absente"]
```

Le [module RAG](ai/rag.py) conserve une clause et ses exclusions dans un seul fragment. La recherche libre exige un score d’au moins 0,38 et du vocabulaire pertinent en commun. Certaines demandes reconnues ciblent directement une section du corpus initial. Les conditions et les guides documentent les conseils. Les prix et les stocks proviennent de la base métier.

### Du conseil à la confirmation

```mermaid
sequenceDiagram
    participant U as Client React
    participant A as FastAPI et agent
    participant M as Serveur MCP
    participant D as SQLite
    U->>A: Besoin, budget et code
    A->>A: Lecture du guide P1
    A->>M: Initialisation puis découverte des outils
    A->>M: rechercher_produits
    M->>D: Lire prix et disponibilités
    M-->>A: Candidats en stock
    A->>M: calculer_panier
    M-->>A: Devis de 6 540 MAD
    A-->>U: Comparaison, source et proposition
    alt Confirmation explicite
        U->>A: Confirmer la proposition
        A->>M: enregistrer_operation
        M->>D: Vérifier le devis et enregistrer la commande
        M-->>A: Numéro et statut
        A-->>U: Commande validée
    else Refus
        U->>A: Refuser la proposition
        A->>D: Supprimer la proposition
        A-->>U: Aucune commande créée
    end
```

Le quatrième outil, `consulter_commandes`, limite le suivi et le service après-vente aux achats du compte connecté. Le [client MCP](backend/mcp_client.py) démarre le processus et découvre les outils. L’[adaptateur LangChain](ai/client.py) réutilise leurs schémas. Le serveur vérifie la session avant chaque opération.

## Configuration et développement

### Variables d’environnement

Le parcours local utilise les valeurs par défaut. Pour personnaliser la configuration, créer un fichier `.env` à la racine à partir de [.env.example](.env.example) et ajouter les variables utiles. Redémarrer le serveur après modification.

| Variable | Valeur par défaut | Utilité |
|---|---|---|
| `SHOP_DATA` | `data` | Répertoire de la base et de l’index. Pour recommencer sur une base neuve, choisir un nouveau dossier sous `data/`. |
| `LLM_MODEL` | vide | Nom du modèle configuré sur le serveur compatible avec les appels d’outils. |
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | URL de base du fournisseur compatible Chat Completions. |
| `LLM_API_KEY` | vide | Clé privée du fournisseur si nécessaire. |

En mode local, les règles de dialogue et les extraits du corpus peuvent manquer des reformulations inhabituelles. Le [planificateur](ai/planner.py) permet à un modèle de proposer une intention, un candidat ou une clause. Les appels invalides déclenchent le retour aux règles locales. Avec un service distant, les questions et certains éléments du contexte peuvent quitter le poste. Utiliser uniquement les données fictives. Garder les clés et les jetons hors de Git.

Pour vérifier les trois appels structurés après configuration, exécuter `.venv\Scripts\python.exe tools\verify_model.py`. Les tests automatisés simulent le fournisseur. Ils ne mesurent pas les performances d’un modèle réel.

### Vérifier les données, l’API et l’interface

Les deux commandes suivantes permettent d’exécuter séparément les étapes d’initialisation que le serveur effectue aussi au démarrage.

```cmd
.venv\Scripts\python.exe -m backend.db
.venv\Scripts\python.exe -m ai.rag
```

La base et l’index se trouvent par défaut dans `data/shop.db`, `data/clauses.faiss` et `data/metadata.json`. La réindexation relit les documents conservés dans SQLite. L’import initial ignore les noms de fichiers déjà présents.

Dans Swagger, exécuter `POST /api/login` avec le corps suivant.

```json
{"email":"sara@shop.test","password":"DemoShop!27"}
```

Cliquer sur **Authorize**, coller la valeur de `token` seule, sans guillemets et sans préfixe `Bearer`, puis valider. Tester `GET /api/products` ou `GET /api/orders`. Terminer par `POST /api/logout` pour révoquer la session. Masquer les jetons dans les captures.

Après modification des sources React, utiliser Node.js et npm pour reconstruire les ressources.

```cmd
cd frontend
npm ci
npm run build
cd ..
```

## Tests et diagnostic

```cmd
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe tools\demo_ia.py
```

Les tests et la démonstration en console utilisent des bases temporaires. Le script de démonstration refuse la dernière proposition pour éviter de valider une commande.

| Suite | Résultat | Contrôles |
|---|---:|---|
| [Backend et MCP](tests/test_backend_mcp.py) | 9/9 | Sessions, découverte MCP, droits, prix, stock, confirmation unique et retours à J+14 et J+15. |
| [IA et RAG](tests/test_ai_rag.py) | 25/25 | Sources, contexte, enchaînement des outils, refus, isolation des comptes, import documentaire et appels structurés simulés. |

Les contrôles de l’interface dans Chromium sont distincts de ces 34 tests Python. Ils couvrent le filtre et sa réinitialisation, la comparaison, la commande simulée, la réindexation et la consultation sur écran étroit.

| Symptôme | Action |
|---|---|
| La racine ouvre Swagger | Vérifier la présence de `frontend/index.html` et de `frontend/dist/app.js`, puis redémarrer FastAPI. |
| Le chat est indisponible | Vérifier `ai/agent.py`, installer `requirements-ai.txt` avec le même interpréteur et relancer le serveur. |
| Réponse HTTP 401 | Se reconnecter et remplacer le jeton dans **Authorize**. |
| Port 8000 occupé | Arrêter la première instance ou lancer `.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8010`. |
