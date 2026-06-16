# B.I.S.T — Fonctionnalités techniques (version courte)

Explication simple de tout le projet : agents, RAG, reranker, stockage, PDF, dashboard.
Chaque partie a un **petit exemple** pour rendre les choses concrètes.

---

## 1. Vue d'ensemble

Tu tapes un sujet → l'app **récupère des articles scientifiques**, les **résume**,
en fait une **synthèse globale**, et te laisse **affiner** (👍 favori / 👎 remplacer)
puis **télécharger un PDF**. Un onglet **Trends** montre des tendances par domaine.

**Stack technique :**
- **Front** : SPA React (statique, servie par nginx).
- **Back** : FastAPI (Python) — agents + RAG.
- **Base** : PostgreSQL (données classiques) + un store vectoriel maison (voir §6).
- **IA** : LLM via AWS Bedrock (Nova) ; embeddings via `sentence-transformers` (local).
- **Déploiement** : Docker (front + back + base).

---

## 2. Les agents

On utilise **CrewAI** : un agent = une « personne » (rôle + objectif) qui parle au LLM.
Il y a **3 agents**, chacun fait une étape.

### 🔍 Collector (Collecteur)
**Rôle** : aller chercher les bons articles.
**Comment** : il interroge **arXiv**, récupère un large lot, puis un **score de
pertinence** (mots-clés, titre, catégorie, fraîcheur) garde les meilleurs.
> *Exemple : tu cherches « docker security » → il récupère 30 articles, les note /100, garde les ~8 meilleurs.*
> ⚠️ Cet agent travaille en **Python pur** (pas d'appel LLM) → rapide et fiable.

### 📝 Summarizer (Résumeur)
**Rôle** : faire le **résumé court (tl;dr)** de chaque article.
**Comment** : pour chaque article, le **RAG** lui donne des passages proches, puis
le LLM écrit un résumé de 5-8 phrases **fidèle au contenu** (interdiction d'inventer).
> *Exemple : un article de 10 pages → « Cet article propose X, teste Y, montre Z. »*

### 🧩 Synthesizer (Synthétiseur)
**Rôle** : faire **LA synthèse globale** (le bloc « AI SYNTHESIS »).
**Comment** : il lit tous les résumés et dégage tendances, convergences, perspectives.
> *Exemple : « Sur 8 articles, 3 tendances ressortent : … »*

**Workflow** : `Collector` → `Summarizer` (×N articles) → `Synthesizer`.

---

## 3. Le RAG (Retrieval-Augmented Generation), from scratch

Le RAG = **retrouver les bons passages** avant de demander au LLM, pour qu'il
réponde sur du **vrai contenu** et pas de mémoire.

**Comment ça marche, en 5 étapes :**
1. **Découpe** les articles en petits passages (par phrases = *chunking sémantique*).
2. Cherche ces passages de **2 façons en même temps** :
   - **BM25** = par **mots exacts** ;
   - **Embeddings** = par **sens** (modèle `all-MiniLM-L6-v2`, voir §4).
3. **Fusionne** les 2 classements (méthode **RRF**).
4. **Re-classe** finement le top avec le **reranker** (§5).
5. Donne les meilleurs passages au LLM.

> *Exemple : tu cherches « self-driving car ». BM25 rate un article qui ne dit que
> « voiture autonome » (mots différents) ; les embeddings le retrouvent par le sens ;
> la fusion le remonte quand même.*

➕ **Base persistante** : les passages sont **stockés sur disque** et **s'accumulent**
entre les recherches → le RAG devient plus riche avec le temps.
➕ **Scalable** : au-delà de quelques milliers de passages, un index **k-means/IVF**
(maison) évite de tout comparer (recherche approchée = ANN).

---

## 4. Les deux modèles « MiniLM »

- **`all-MiniLM-L6-v2`** = le **bi-encoder** (embeddings). Transforme un texte en un
  **vecteur de 384 nombres** qui capte le *sens*. **Rapide** → pré-tri large.
  > *« voiture autonome » et « self-driving car » → vecteurs proches.*

- **`ms-marco-MiniLM-L-6-v2`** = le **cross-encoder** (reranker, §5). Lit la
  **requête + un passage ensemble** et donne une note. **Précis mais plus lent**
  → re-trie juste les ~20 meilleurs.

Ces 2 modèles sont **locaux et gratuits** (téléchargés une fois) → **aucune API payante** pour les embeddings.

---

## 5. Le reranker, c'est quoi ?

Un **second tri, plus fin**. Le premier tri (BM25 + embeddings) ramène ~20 passages
« sûrement pertinents ». Le reranker les **relit un par un avec la question** et les
re-classe par vraie pertinence.

> *Exemple : pour « attention efficace en mémoire », deux passages contiennent les
> mots. Le reranker met devant celui qui parle vraiment d'efficacité mémoire, pas
> celui qui dit juste « we pay attention to… ».*

---

## 6. Où sont stockées les données ?

Il y a **deux stockages séparés**. ⚠️ On **n'utilise PAS pgvector**.

### a) PostgreSQL — données « classiques »
Base relationnelle standard. Elle stocke : les **articles** archivés, les **tendances
du dashboard**, les **articles Semantic Scholar**. Du texte et des nombres, **pas de vecteurs**.

### b) Store vectoriel maison (NumPy, sur disque) — pour le RAG
Les **embeddings** (vecteurs de sens) ne vont **pas** dans PostgreSQL. Ils sont gérés
à part, **codés à la main avec NumPy** :
- chaque passage → un **vecteur de 384 nombres** ;
- tous les vecteurs sont empilés dans **un tableau NumPy sauvé en fichier** (`.kb_store`) ;
- la recherche = un **calcul de similarité (cosinus)** sur tout le tableau, + un
  **regroupement k-means** maison quand il y en a beaucoup.

> *Exemple : 10 000 passages = une matrice 10 000 × 384 dans un fichier ; la requête
> devient un vecteur et NumPy ressort les plus proches en quelques millisecondes.*

### NumPy maison vs pgvector — lequel ?

| | NumPy « from scratch » (actuel) | pgvector (extension Postgres) |
|---|---|---|
| **Fort** | tu maîtrises et tu l'expliques · zéro dépendance · parfait à petite échelle | vecteurs **dans la base** (filtres SQL + similarité) · passe à l'échelle · prêt prod |
| **Faible** | tout en RAM · ne tient pas des millions de vecteurs · persistance gérée à la main | dépendance à installer · « boîte noire » (moins pédagogique) · surdimensionné ici |

👉 **Pour ce projet (soutenance + petite échelle + contrainte « from scratch ») : on
reste sur NumPy.** On passerait à pgvector seulement pour un vrai produit avec
beaucoup de données et d'utilisateurs.

---

## 7. Les actions de l'utilisateur

### Sur un **article**
- **👍 Favori** : ajoute l'article à une **liste Favoris permanente** (gardée entre
  les recherches et au rafraîchissement) et le **remonte en première position**.
- **🔖 Save** : ajoute l'article à la **reading list** (« à lire plus tard »), permanente.
- **👎 Remplacer** : échange l'article contre un nouveau plus pertinent (voir §8).
  La synthèse globale **ne change pas** automatiquement.

### Sur la **synthèse**
- **👎** : régénère la synthèse **sous un autre angle** (nouvelle formulation).

> 💾 Favoris, reading list et dernière session sont mémorisés **dans le navigateur**
> (localStorage) → **sans login**, et conservés après un rafraîchissement de page.

---

## 8. Comment sont générés les nouveaux résumés / articles

### Régénérer la synthèse (👎 synthèse)
On renvoie tous les résumés au **Synthesizer** avec une **consigne d'angle**
différente → texte clairement différent.
> *Exemple d'angles : « insiste sur les désaccords », « insiste sur les problèmes ouverts ».*

### Remplacer un article (👎 article) — comment le nouveau est choisi
1. On rappelle **arXiv** pour le même sujet (large lot).
2. On **exclut** les articles déjà affichés (par identifiant / lien).
3. On **score** les restants par pertinence et on prend **le meilleur**.
4. Le **Summarizer** lui fait un résumé (RAG + LLM).
5. Le front **remplace** l'ancienne carte par la nouvelle.
> *Exemple : tu 👎 un article « trop ancien » → l'app prend l'article suivant le
> plus pertinent (hors ceux déjà vus) et le résume.*

---

## 9. Le rapport PDF

Bouton **« Download PDF »** (sur la carte de synthèse). Le PDF contient :
- la **synthèse globale**,
- pour **chaque article** : titre, auteurs, date, **résumé** et **lien** vers l'article.

👉 Le PDF est construit à partir des **articles actuellement affichés**. Donc si tu
as **remplacé** un article (👎), c'est **le nouvel article** qui est dans le PDF
(pas l'ancien) — automatiquement.

---

## 10. Le dashboard (Trends)

Tendances par **domaine scientifique** (articles/an, citations, articles les plus
cités) via **Semantic Scholar**.

- **Agrégation** : on transforme la liste brute d'articles d'un domaine en
  **chiffres-clés** (courbe par année, total de citations, top des plus cités).
- **Lecture rapide** : ces résultats sont **stockés en base**, et le dashboard
  **lit la base** → instantané, **aucun appel externe au chargement**.
- **Mise à jour** : un **cron job** (tâche planifiée) rafraîchit la base en
  arrière-plan, à intervalle régulier.

> *Exemple : pour « Computer Science », ~100 articles bruts → « 95 articles · 45 778
> citations · courbe par année · 24 plus cités » → stocké et affiché.*

---

## 11. Schéma du workflow

Voir le fichier **`workflow.drawio`** (ouvre-le sur https://app.diagrams.net) :
les **2 parcours** (① Recherche, ② Tendances/Dashboard avec le cron job), du clic
utilisateur jusqu'au PDF.
