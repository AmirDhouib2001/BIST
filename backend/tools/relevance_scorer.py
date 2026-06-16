"""
Système de scoring de pertinence pour les articles scientifiques
Amélioré avec : phrases exactes, bigrammes, normalisation L1
"""
from typing import List, Dict
import re
from collections import Counter
import math

# Mapping mot-clé → catégories arXiv pertinentes
# Permet de booster les articles dans la bonne catégorie
KEYWORD_CATEGORY_HINTS = {
    # Machine Learning / IA
    'machine learning':    ['cs.LG', 'stat.ML', 'cs.AI'],
    'deep learning':       ['cs.LG', 'cs.CV', 'cs.NE'],
    'neural network':      ['cs.LG', 'cs.NE', 'cs.AI'],
    'reinforcement learning': ['cs.LG', 'cs.AI'],
    'llm':                 ['cs.CL', 'cs.AI', 'cs.LG'],
    'transformer':         ['cs.CL', 'cs.LG'],
    'nlp':                 ['cs.CL', 'cs.AI'],
    # DevOps / Cloud
    'docker':              ['cs.DC', 'cs.OS', 'cs.SE', 'cs.NI'],
    'kubernetes':          ['cs.DC', 'cs.OS', 'cs.NI'],
    'container':           ['cs.DC', 'cs.OS'],
    'microservices':       ['cs.DC', 'cs.SE', 'cs.NI'],
    'cloud':               ['cs.DC', 'cs.NI', 'cs.SE'],
    'devops':              ['cs.SE', 'cs.DC'],
    # Sécurité
    'cybersecurity':       ['cs.CR', 'cs.NI'],
    'security':            ['cs.CR'],
    # Général CS
    'algorithm':           ['cs.DS', 'cs.CC'],
    'distributed':         ['cs.DC'],
    'database':            ['cs.DB'],
    'computer vision':     ['cs.CV'],
}

class RelevanceScorer:
    """Calcule un score de pertinence pour chaque article"""
    
    def __init__(self, keyword: str):
        """
        Initialise le scorer avec le mot-clé de recherche
        
        Args:
            keyword: Mot-clé de recherche de l'utilisateur
        """
        self.keyword = keyword.strip().lower()
        self.keyword_terms = self._extract_terms(keyword)
        # ✅ Bigrammes du mot-clé
        self.keyword_bigrams = self._extract_bigrams(self.keyword_terms)
        # Vrai si le mot-clé est une phrase multi-mots
        self.is_phrase = len(self.keyword_terms) > 1
        # Catégories arXiv pertinentes pour ce mot-clé
        self.relevant_categories = self._get_relevant_categories(keyword)
    
    def _get_relevant_categories(self, keyword: str) -> List[str]:
        """Retourne les catégories arXiv pertinentes pour le mot-clé"""
        kw_lower = keyword.strip().lower()
        # Recherche exacte d'abord
        if kw_lower in KEYWORD_CATEGORY_HINTS:
            return KEYWORD_CATEGORY_HINTS[kw_lower]
        # Recherche partielle (ex: "deep learning classification" → match "deep learning")
        for hint_key, categories in KEYWORD_CATEGORY_HINTS.items():
            if hint_key in kw_lower or kw_lower in hint_key:
                return categories
        # Fallback général CS
        return ['cs.LG', 'cs.AI', 'cs.DC', 'cs.SE', 'cs.CR', 'cs.CV', 'cs.CL', 'stat.ML']
    
    def _extract_terms(self, text: str) -> List[str]:
        """Extrait les termes d'un texte (tokenization simple)"""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        terms = [t for t in text.split() if len(t) > 2]
        return terms
    
    def _extract_bigrams(self, terms: List[str]) -> List[str]:
        """Construit les bigrammes (paires de mots consécutifs)"""
        return [f"{terms[i]} {terms[i+1]}" for i in range(len(terms) - 1)]

    def _exact_phrase_score(self, text: str) -> float:
        """
        Score fort si la phrase exacte du mot-clé est présente dans le texte.
        C'est le signal le plus fiable pour la pertinence.
        
        Returns:
            1.0 si la phrase est trouvée, 0.0 sinon
        """
        text_lower = text.lower()
        if self.keyword in text_lower:
            return 1.0
        return 0.0

    def _bigram_score(self, text: str) -> float:
        """
        Score basé sur la présence de bigrammes du mot-clé dans le texte.
        Gère les requêtes de 3+ mots (ex: "deep learning neural networks").
        
        Returns:
            Ratio de bigrammes trouvés (0-1)
        """
        if not self.keyword_bigrams:
            return 0.0
        text_lower = text.lower()
        found = sum(1 for bg in self.keyword_bigrams if bg in text_lower)
        return found / len(self.keyword_bigrams)

    def _calculate_keyword_frequency_score(self, text: str) -> float:
        """
        Score basé sur la fréquence des termes du mot-clé.
        Pénalisé si la phrase exacte est absente (pour éviter les faux positifs).
        """
        text_terms = self._extract_terms(text)
        
        if not text_terms:
            return 0.0
        
        matches = sum(1 for term in text_terms if term in self.keyword_terms)
        score = matches / len(text_terms)
        
        # ✅ Bonus si tous les termes sont présents
        all_terms_present = all(term in text_terms for term in self.keyword_terms)
        if all_terms_present:
            score *= 1.5
        
        # ✅ NOUVEAU : Pénalité si requête multi-mots mais phrase exacte absente
        # Évite de scorer haut un article avec "learning" sans "machine"
        if self.is_phrase and self._exact_phrase_score(text) == 0.0:
            score *= 0.4  # Forte pénalité : score divisé par ~2.5
        
        return min(score, 1.0)
    
    def _calculate_title_match_score(self, title: str) -> float:
        """
        Score basé sur la correspondance dans le titre.
        Priorise fortement la phrase exacte dans le titre.
        """
        title_lower = title.lower()
        title_terms = self._extract_terms(title)
        
        # ✅ Phrase exacte dans le titre = score maximal
        exact_phrase_in_title = self.keyword in title_lower
        # ✅ Tous les bigrammes dans le titre
        all_bigrams_in_title = all(bg in title_lower for bg in self.keyword_bigrams) if self.keyword_bigrams else True
        # Tous les termes dans le titre
        all_terms_in_title = all(term in title_terms for term in self.keyword_terms)
        # Au moins un terme dans le titre
        any_term_in_title = any(term in title_terms for term in self.keyword_terms)
        
        if exact_phrase_in_title:
            return 1.0
        elif all_bigrams_in_title and self.keyword_bigrams:
            return 0.85
        elif all_terms_in_title:
            # ✅ Pénalité si multi-mots : "machine" ET "learning" séparés dans le titre
            # n'est pas aussi bon que "machine learning" ensemble
            return 0.65 if self.is_phrase else 0.8
        elif any_term_in_title:
            # Pénalité encore plus forte pour un match partiel sur une phrase
            return 0.25 if self.is_phrase else 0.5
        else:
            return 0.0
    
    def _calculate_tf_idf_score(self, article: Dict, all_articles: List[Dict]) -> float:
        """
        Score TF-IDF avec prise en compte des bigrammes.
        """
        article_text = f"{article['title']} {article['summary']}".lower()
        article_terms = self._extract_terms(article_text)
        
        if not article_terms:
            return 0.0
        
        term_freq = Counter(article_terms)
        score = 0.0
        
        # Score sur les termes individuels
        for keyword_term in self.keyword_terms:
            if keyword_term in term_freq:
                tf = term_freq[keyword_term] / len(article_terms)
                doc_count = sum(
                    1 for art in all_articles 
                    if keyword_term in self._extract_terms(
                        f"{art['title']} {art['summary']}".lower()
                    )
                )
                idf = math.log(len(all_articles) / max(doc_count, 1))
                score += tf * idf
        
        # ✅ NOUVEAU : Bonus fort si la phrase exacte est dans le résumé
        if self.keyword in article_text:
            # Compter les occurrences de la phrase exacte
            phrase_count = article_text.count(self.keyword)
            score += 0.3 * phrase_count
        
        # ✅ NOUVEAU : Bonus pour les bigrammes trouvés
        for bigram in self.keyword_bigrams:
            if bigram in article_text:
                bigram_count = article_text.count(bigram)
                score += 0.15 * bigram_count

        return min(score / max(len(self.keyword_terms), 1), 1.0)
    
    def _calculate_recency_score(self, published_date: str, newest_date: str) -> float:
        """Score basé sur la récence de l'article"""
        try:
            from datetime import datetime
            article_date = datetime.strptime(published_date, '%Y-%m-%d')
            newest = datetime.strptime(newest_date, '%Y-%m-%d')
            days_diff = (newest - article_date).days
            return max(0, 1 - (days_diff / 365))
        except Exception:
            return 0.5
    
    def _calculate_category_score(self, article: Dict) -> float:
        """
        Bonus si l'article est dans une catégorie arXiv pertinente.
        Punit fortement les articles complètement hors domaine.
        """
        categories = article.get('categories', [])
        primary = article.get('primary_category', '')
        
        if not categories and not primary:
            return 0.5  # Pas d'info, score neutre
        
        all_cats = set(categories)
        if primary:
            all_cats.add(primary)
        
        # Vérifier si au moins une catégorie pertinente est présente
        for rel_cat in self.relevant_categories:
            for art_cat in all_cats:
                if art_cat.startswith(rel_cat.split('.')[0]):  # Match famille (cs, stat, eess)
                    if art_cat == rel_cat:  # Match exact → bonus fort
                        return 1.0
                    elif art_cat.split('.')[0] == rel_cat.split('.')[0]:  # Même famille
                        return 0.6
        
        # Hors domaine complètement (ex: physique, maths pures)
        return 0.1

    def calculate_relevance_score(
        self, 
        article: Dict, 
        all_articles: List[Dict],
        newest_date: str
    ) -> float:
        """
        Score de pertinence global avec poids ajustés pour favoriser
        la correspondance de phrase exacte plutôt que les mots isolés.
        """
        text = f"{article['title']} {article['summary']}"
        
        # ✅ Poids réajustés avec bonus catégorie
        WEIGHTS = {
            'exact_phrase':   0.30,  # 30% — signal le plus fort
            'title_match':    0.25,  # 25% — titre très discriminant
            'tf_idf':         0.20,  # 20% — fréquence dans le corpus
            'category':       0.15,  # 15% — NOUVEAU : bon domaine arXiv ?
            'keyword_freq':   0.07,  # 7%  — fréquence brute
            'recency':        0.03,  # 3%  — fraîcheur (secondaire)
        }
        
        exact_score    = self._exact_phrase_score(text)
        title_score    = self._calculate_title_match_score(article['title'])
        tfidf_score    = self._calculate_tf_idf_score(article, all_articles)
        category_score = self._calculate_category_score(article)
        freq_score     = self._calculate_keyword_frequency_score(text)
        recency_score  = self._calculate_recency_score(article['published'], newest_date)
        
        final_score = (
            exact_score    * WEIGHTS['exact_phrase'] +
            title_score    * WEIGHTS['title_match'] +
            tfidf_score    * WEIGHTS['tf_idf'] +
            category_score * WEIGHTS['category'] +
            freq_score     * WEIGHTS['keyword_freq'] +
            recency_score  * WEIGHTS['recency']
        )
        
        return round(final_score * 100, 2)
    
    def rank_articles(self, articles: List[Dict], top_n: int = 10) -> List[Dict]:
        """
        Classe les articles par pertinence et retourne les N meilleurs.
        """
        if not articles:
            return []
        
        newest_date = max(article['published'] for article in articles)
        
        scored_articles = []
        for article in articles:
            score = self.calculate_relevance_score(article, articles, newest_date)
            article_with_score = article.copy()
            article_with_score['relevance_score'] = score
            scored_articles.append(article_with_score)
        
        scored_articles.sort(key=lambda x: x['relevance_score'], reverse=True)
        return scored_articles[:top_n]
    
    def explain_score(self, article: Dict, all_articles: List[Dict], newest_date: str) -> Dict:
        """Explique le score de pertinence d'un article (debug)"""
        text = f"{article['title']} {article['summary']}"
        return {
            'title': article['title'][:60] + '...',
            'exact_phrase_score': self._exact_phrase_score(text),
            'bigram_score': self._bigram_score(text),
            'title_match_score': self._calculate_title_match_score(article['title']),
            'tf_idf_score': self._calculate_tf_idf_score(article, all_articles),
            'keyword_freq_score': self._calculate_keyword_frequency_score(text),
            'recency_score': self._calculate_recency_score(article['published'], newest_date),
            'final_score': self.calculate_relevance_score(article, all_articles, newest_date)
        }
