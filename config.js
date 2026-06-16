// Configuration front : URL de base de l'API backend (FastAPI).
// En dev docker-compose, le backend est exposé sur localhost:8000.
// Modifiable sans rebuild (ex: injecté par le serveur en prod).
window.API_BASE = window.API_BASE || "http://localhost:8001";
