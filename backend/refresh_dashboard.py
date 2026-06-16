#!/usr/bin/env python3
"""
Rafraîchit les snapshots du dashboard (Semantic Scholar -> PostgreSQL).

À lancer périodiquement (cron, scheduler, ou service docker dédié) :
    python refresh_dashboard.py

N'importe PAS l'app FastAPI ni les agents CrewAI : seulement la logique
d'ingestion du dashboard (léger et rapide).
"""
from dotenv import load_dotenv
load_dotenv()

from dashboard_service import refresh_all_trends

if __name__ == "__main__":
    stats = refresh_all_trends()
    print(f"Résultat : {stats}")
