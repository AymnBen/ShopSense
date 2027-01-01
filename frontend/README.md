# ShopSense · Partie 3 — Interface React

**Hamza Kharbouch** ([Hamza-kh20](https://github.com/Hamza-kh20)) · 3ACINFO · Université Mundiapolis

Le dossier contient les sources React et la version compilée de l’interface. FastAPI sert la boutique, les ressources locales et les routes de l’API sur le même port. Les commandes et paiements sont fictifs.

## Lancement dans CMD

Extraire le dossier `frontend` directement dans le dépôt [ShopSense](https://github.com/AymnBen/ShopSense). Le fichier `frontend\index.html` doit se trouver à côté de `frontend\dist` et `frontend\src`. Conserver les parties 1 et 2 à la racine du projet.

Une fois les dépendances Python de la partie 2 installées, arrêter l’ancien serveur avec Ctrl+C puis exécuter ces commandes depuis le dépôt.

```cmd
cd /d A:\ShopSense
.venv\Scripts\python.exe run.py
```

Ouvrir [la boutique](http://127.0.0.1:8000/). La [page de santé](http://127.0.0.1:8000/api/health) doit indiquer `"ai":true` et `"frontend":true`. Le lien [Swagger](http://127.0.0.1:8000/docs) reste disponible. Si la racine affiche Swagger, vérifier le chemin des fichiers, redémarrer le serveur et actualiser avec Ctrl+F5.

Sur un nouveau PC équipé de Python 3.12 64 bits, créer l’environnement avant le premier lancement depuis la racine du dépôt.

```cmd
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
.venv\Scripts\python.exe -m pytest -q
```

## Parcours de démonstration

Les boutons de connexion chargent des profils fictifs. Choisir le profil puis cliquer sur **Se connecter**. Les comptes de démonstration sont indépendants des comptes GitHub.

| Profil | Parcours à vérifier |
|---|---|
| Sara | Consulter les suggestions, filtrer le catalogue, comparer jusqu’à trois modèles, gérer le panier et les commandes. |
| Hamza | Ouvrir les commandes et examiner les conditions de retour d’un article livré. |
| Leïla | Interroger l’assistant sur le suivi de commande. |
| Catalogue | Modifier une fiche avec confirmation et gérer les promotions. |
| Service | Traiter les retours, suivre les livraisons, gérer les comptes, importer des documents et consulter le journal. |

### Exemple de bout en bout

1. Avec Sara, ouvrir le catalogue, choisir **Ordinateurs**, saisir **8000** et cocher **En stock**. Avec la base initiale, cinq produits restent visibles.
2. Ajouter PC-01 au panier. Réinitialiser les filtres et vérifier que le panier contient toujours un article.
3. Ouvrir le panier, entrer `CAMPUS10`, conserver la livraison standard et cliquer sur **Calculer**. Le total initial est de **6 540 MAD** pour une unité. Ouvrir le récapitulatif puis refuser pour laisser le stock intact.
4. Dans **Assistant**, choisir la question sur le portable pour programmer. Déplier la source P1, consulter la comparaison et repérer les appels aux outils. Une commande n’est enregistrée qu’après confirmation explicite.
5. Dans une nouvelle conversation, demander « Montre-moi les smartphones en stock à moins de 3 000 MAD. » puis « Et en moins cher ? ». Le fil conserve les critères.
6. Sur un écran étroit, utiliser le bouton **Menu** pour ouvrir la navigation. Vérifier les filtres et la consultation des sources.

## Organisation et compilation

| Fichier | Fonction |
|---|---|
| `src/main.jsx` | Connexion, navigation selon le rôle, formulaires, assistant, appels HTTP et confirmations. |
| `src/Product.jsx` | Illustrations vectorielles des produits. |
| `src/style.css` | Mise en page, composants et adaptation aux écrans étroits. |
| `dist/` | JavaScript, CSS et polices servis par FastAPI sous `/assets`. |
| `package.json`, `package-lock.json` | Commandes et versions des dépendances de compilation. |
| `LICENCES.txt` | Mentions des bibliothèques et polices. |

Node.js et npm sont utiles pour recompiler après une modification des sources. Pour cela, depuis la racine du dépôt, avec une connexion au registre npm lors de l’installation, exécuter les commandes suivantes.

```cmd
cd frontend
npm ci
npm run build
cd ..
```

Actualiser le navigateur avec Ctrl+F5. La commande `npm test` contrôle la compilation. Les parcours interactifs ci-dessus complètent cette vérification. Les tests Python couvrent le backend et l’assistant.

## Publication

Vérifier le compte utilisé pour la publication et l’identité de la personne qui signe le commit. Sur un ordinateur partagé, les commandes `git config user.name` et `git config user.email` peuvent encore indiquer le membre précédent. Après relecture et tests, créer la branche depuis le dépôt à jour.

```cmd
git switch -c feature/frontend
git add frontend
git diff --cached --stat
git commit -m "feat: integrate React storefront, assistant and staff dashboards"
git push -u origin feature/frontend
```

Créer ensuite une [pull request vers main](https://github.com/AymnBen/ShopSense/compare/main...feature/frontend). Conserver les fichiers compilés avec les sources pour le démarrage direct depuis FastAPI. Exclure les données locales, les fichiers de configuration privés et le dossier node_modules.
