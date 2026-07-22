"""Serveur MCP exposant l'ERP factice.
Règle non négociable : les read_* sont libres, les write_* exigent
confirmation ET clé d'idempotence."""
import uuid
from datetime import datetime, UTC

from mcp.server.fastmcp import FastMCP
from erp.fake_erp import CLIENTS, FACTURES, STOCK, AUDIT, _IDEMPOTENCY

mcp = FastMCP("erp-demo")


def _audit(outil: str, args: dict, resultat: str) -> None:
    AUDIT.append({"at": datetime.now(UTC).isoformat(), "tool": outil,
                  "args": args, "result": resultat})


# ---------- LECTURE : sans confirmation ----------
@mcp.tool()
def read_client(client_id: str) -> dict:
    """Fiche client : nom, encours, plafond, délai de paiement."""
    c = CLIENTS.get(client_id)
    _audit("read_client", {"client_id": client_id}, "ok" if c else "not_found")
    return c | {"id": client_id} if c else {"error": f"client {client_id} inconnu"}


@mcp.tool()
def read_factures(client_id: str, statut: str = "") -> list[dict]:
    """Factures d'un client. statut : 'payee', 'impayee', ou vide pour toutes."""
    out = [f | {"id": k} for k, f in FACTURES.items()
           if f["client"] == client_id and (not statut or f["statut"] == statut)]
    _audit("read_factures", {"client_id": client_id, "statut": statut}, f"{len(out)} résultats")
    return out


@mcp.tool()
def read_stock(reference: str) -> dict:
    """Stock disponible pour une référence produit."""
    q = STOCK.get(reference)
    _audit("read_stock", {"reference": reference}, str(q))
    return {"reference": reference, "quantite": q} if q is not None \
        else {"error": f"référence {reference} inconnue"}


@mcp.tool()
def read_encours_total() -> dict:
    """Encours total et taux d'occupation des plafonds, tous clients."""
    total = sum(c["encours"] for c in CLIENTS.values())
    plaf = sum(c["plafond"] for c in CLIENTS.values())
    _audit("read_encours_total", {}, str(total))
    return {"encours_total": total, "plafond_total": plaf,
            "taux_occupation": round(total / plaf, 3)}


# ---------- ÉCRITURE : confirmation + idempotence obligatoires ----------
@mcp.tool()
def write_relance_facture(facture_id: str, confirmed: bool = False,
                          idempotency_key: str = "") -> dict:
    """Marque une facture comme relancée.
    Exige confirmed=True ET une idempotency_key : sans elles, refus."""
    if not confirmed:
        return {"error": "confirmation_required",
                "message": f"Confirmer la relance de {facture_id} ? "
                           f"Rappeler avec confirmed=True et une idempotency_key."}
    if not idempotency_key:
        return {"error": "idempotency_key_required",
                "message": "Toute écriture exige une clé d'idempotence."}

    if idempotency_key in _IDEMPOTENCY:
        return _IDEMPOTENCY[idempotency_key] | {"replayed": True}

    f = FACTURES.get(facture_id)
    if not f:
        return {"error": f"facture {facture_id} inconnue"}

    f["relances"] = f.get("relances", 0) + 1
    res = {"ok": True, "facture_id": facture_id, "relances": f["relances"]}
    _IDEMPOTENCY[idempotency_key] = res
    _audit("write_relance_facture", {"facture_id": facture_id,
                                     "idempotency_key": idempotency_key}, "ok")
    return res


@mcp.tool()
def read_audit(limit: int = 20) -> list[dict]:
    """Journal d'audit : qui a appelé quoi, quand, avec quel résultat."""
    return AUDIT[-limit:]


if __name__ == "__main__":
    mcp.run()
