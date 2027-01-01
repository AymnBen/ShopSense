# ShopSense · Partie 1

**Aymen Benbouhia** ([AymnBen](https://github.com/AymnBen)) · Université Mundiapolis · 3ACINFO · IA V3

Cette partie fournit l’API FastAPI, la base SQLite et le serveur FastMCP. Elle fonctionne sans interface React, sans modèle de langage et sans clé d’API. Le paiement et les comptes sont fictifs.

## Lancer le backend sous Windows

Installer Python 3.12 (64 bits). Ouvrir PowerShell dans le dossier contenant ce fichier et lancer les commandes suivantes.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe run.py
```

La base de démonstration se crée au premier lancement dans `data/shop.db`. Le dossier peut être modifié avec `SHOP_DATA` dans un fichier local `.env`. Le serveur démarre en local sur le port 8000. Utiliser Ctrl+C pour l’arrêter.

- [Swagger et routes interactives](http://127.0.0.1:8000/docs)
- [État des composants](http://127.0.0.1:8000/api/health)
- [Schéma OpenAPI](http://127.0.0.1:8000/openapi.json)

## Vérifier un panier dans Swagger

1. Ouvrir `POST /api/login`, cliquer sur **Try it out**, puis envoyer le JSON suivant.

   ```json
   {"email":"sara@shop.test","password":"DemoShop!27"}
   ```

2. Copier la valeur du champ `token`. Pour chaque requête protégée, saisir `Bearer`, une espace puis cette valeur dans le champ `authorization`.
3. Dans `PUT /api/cart/{ref}`, saisir `PC-01` et le corps `{"qty":1}`.
4. Dans `POST /api/quote`, envoyer `{"op":"création","code":"CAMPUS10","mode":"standard"}`. Sur la base initiale, le total est de **6 540 MAD**, soit 7 200 MAD moins 720 MAD de remise et 60 MAD de livraison en plus.
5. Pour simuler une commande, envoyer ce même corps à `POST /api/prepare`. Vérifier le récapitulatif et copier son champ `id`. Le stock reste inchangé à cette étape.
6. Confirmer avec `POST /api/confirm/{key}` en remplaçant `key` par cet identifiant. Vérifier `GET /api/orders` et le stock de PC-01 dans `GET /api/products`. Pour abandonner avant confirmation, utiliser `DELETE /api/confirm/{key}`.

## Organisation

| Fichier | Responsabilité |
|---|---|
| `backend/main.py` | Sessions, droits, routes REST, gestion des erreurs et connexion aux autres modules |
| `backend/schema.sql` | Tables, relations, clés et contraintes SQLite |
| `backend/db.py` | Transactions, authentification et initialisation de 10 clients, 2 comptes boutique, 50 produits, 4 promotions et 20 commandes |
| `backend/business.py` | Prix et stocks en base, calcul du panier, contrôles des délais et confirmations à usage unique |
| `backend/mcp_client.py` | Démarrage du processus MCP, découverte et appels via le transport stdio |
| `mcp_server/server.py` | Outils rechercher_produits, consulter_commandes, calculer_panier et enregistrer_operation |
| `tests/test_backend_mcp.py` | Neuf cas de test sur des bases temporaires, dont les limites du retour à 14 et 15 jours |

Le client MCP démarre le serveur à la demande. Aucun autre terminal n’est nécessaire. Lors d’une confirmation client, l’API transmet au serveur MCP la session authentifiée et l’identifiant du devis. Le serveur vérifie le propriétaire, les quantités et les montants avant de valider l’écriture dans une transaction.

## Profils de démonstration

Tous les comptes utilisent le mot de passe fictif `DemoShop!27`. La démonstration doit rester sur la machine locale.

| Compte | Exemple |
|---|---|
| sara@shop.test | Préparer un achat et consulter ses commandes |
| hamza@shop.test | Demander le retour du casque de la commande CMD-2046 |
| catalogue@shop.test | Modifier les produits, les stocks et les promotions |
| service@shop.test | Traiter les retours, gérer les comptes et faire progresser les livraisons |

## Intégration avec les autres parties

La racine ouvre Swagger tant que les fichiers `frontend/index.html` et `frontend/dist/app.js` ne sont pas présents. Les routes de discussion, d’importation et de réindexation répondent HTTP 503 jusqu’à l’ajout de la partie IA.

Reda apporte `ai/`, `corpus/` et les dépendances IA. Les nouveaux documents du corpus sont importés au redémarrage, même si la base a été créée auparavant. Hamza apporte `frontend/` avec les ressources compilées. Redémarrer FastAPI après chaque intégration. Ne jamais versionner `.env`, `.venv/` ou `data/`.
