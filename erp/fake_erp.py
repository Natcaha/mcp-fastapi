"""ERP bidon en mémoire. Aucun vrai système ne doit être touché en Phase 4."""
from datetime import date

CLIENTS = {
    "C001": {"nom": "Acme SARL", "encours": 12500.0, "plafond": 20000.0, "delai": 30},
    "C002": {"nom": "Globex SA", "encours": 48200.0, "plafond": 50000.0, "delai": 45},
    "C003": {"nom": "Initech",   "encours": 3100.0,  "plafond": 10000.0, "delai": 30},
}
FACTURES = {
    "F2026-001": {"client": "C001", "montant": 4500.0, "statut": "payee",   "echeance": "2026-06-15"},
    "F2026-002": {"client": "C001", "montant": 8000.0, "statut": "impayee", "echeance": "2026-07-01"},
    "F2026-003": {"client": "C002", "montant": 48200.0, "statut": "impayee", "echeance": "2026-06-20"},
}
STOCK = {"WIDGET-A": 142, "WIDGET-B": 0, "SERVICE-X": 999}

# Journal d'audit : toute écriture y laisse une trace (T4.8)
AUDIT: list[dict] = []
_IDEMPOTENCY: dict[str, dict] = {}
