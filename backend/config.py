"""
Configuration de l'application
"""
import os
import json
from typing import Dict, Optional


class Config:
    """Classe de configuration centralisée"""
    
    # Base de données
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = os.getenv('DB_PORT', '5433')
    DB_NAME = os.getenv('DB_NAME', 'veille_scientifique')
    DB_USER = os.getenv('DB_USER', 'veille_user')
    DB_PASSWORD = os.getenv('DB_PASSWORD', 'veille_password')
    
    # API LLM (Compatible OpenAI - Actuellement configuré pour Google AI Studio)
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
    OPENAI_API_BASE = os.getenv('OPENAI_API_BASE', 'https://generativelanguage.googleapis.com/v1beta/openai/')
    OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'openai/gemini-2.0-flash')

    MAX_ARTICLES_DEFAULT = int(os.getenv('MAX_ARTICLES_DEFAULT', '10'))
    REPORTS_DIR = os.getenv('REPORTS_DIR', 'reports')
    
    # AWS Secrets Manager Configuration
    AWS_SECRET_NAME = os.getenv('AWS_SECRET_NAME', 'veille_scientifique_secrets')
    AWS_REGION = os.getenv('AWS_REGION', 'eu-west-3')

    @classmethod
    def load_secrets(cls):
        """
        Charge les secrets depuis AWS Secrets Manager en production.
        Si cela échoue (ex: en local), utilise les variables d'environnement (.env).
        """
        if os.getenv('ENVIRONMENT') == 'production' or os.getenv('USE_AWS_SECRETS') == 'true':
            try:
                import boto3
                from botocore.exceptions import ClientError
                
                print(f"🔐 [AWS] Tentative de récupération des secrets : {cls.AWS_SECRET_NAME}")
                session = boto3.session.Session()
                client = session.client(service_name='secretsmanager', region_name=cls.AWS_REGION)
                
                get_secret_value_response = client.get_secret_value(SecretId=cls.AWS_SECRET_NAME)
                secret = json.loads(get_secret_value_response['SecretString'])
                
                # Surcharge de la clé API si trouvée dans le secret
                if 'OPENAI_API_KEY' in secret:
                    cls.OPENAI_API_KEY = secret['OPENAI_API_KEY']
                    print("✅ [AWS] Clé API chargée depuis Secrets Manager.")
                
            except Exception as e:
                print(f"⚠️ [AWS] Impossible de charger Secrets Manager, fallback sur .env : {e}")
        else:
            print("💻 [Local] Utilisation des variables d'environnement locales (.env)")
    
    @classmethod
    def validate(cls) -> Dict[str, bool]:
        """
        Valide la configuration
        
        Returns:
            Dictionnaire avec les statuts de validation
        """
        return {
            'openai_api_key': bool(cls.OPENAI_API_KEY and cls.OPENAI_API_KEY != 'your_openrouter_api_key_here'),
            'db_config': all([cls.DB_HOST, cls.DB_PORT, cls.DB_NAME, cls.DB_USER, cls.DB_PASSWORD])
        }
    
    @classmethod
    def get_db_url(cls) -> str:
        """
        Retourne l'URL de connexion à la base de données
        
        Returns:
            URL de connexion PostgreSQL
        """
        return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"

