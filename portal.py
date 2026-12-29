"""Segueix les actualitzacions de tot el catàleg de Transparència Catalunya."""
import os
import sqlite3
import sys
import urllib.parse
from datetime import date

from fonts import SOCRATA, baixa_json

DOMINI = "analisi.transparenciacatalunya.cat"
ESQUEMA = """CREATE TABLE IF NOT EXISTS portal(
  id TEXT PRIMARY KEY, nom TEXT, categoria TEXT, dades TEXT, url TEXT, nou TEXT)"""


def cataleg():
    token = os.environ.get("SOCRATA_TOKEN")
    caps = {"X-App-Token": token} if token else {}
    datasets, inici = [], 0
    while True:
        q = urllib.parse.urlencode({"domains": DOMINI, "search_context": DOMINI,
                                    "only": "datasets", "limit": 100, "offset": inici})
        resposta = baixa_json(f"{SOCRATA}/api/catalog/v1?{q}", caps)
        for r in resposta["results"]:
            d = r["resource"]
            datasets.append({
                "id": d["id"], "nom": d["name"],
                "categoria": r.get("classification", {}).get("domain_category") or "Sense categoria",
                "dades": str(d.get("data_updated_at") or d.get("updatedAt") or "")[:10],
                "url": f"{SOCRATA}/d/{d['id']}"})
        inici += 100
        if not resposta["results"] or inici >= resposta["resultSetSize"]:
            return datasets


def llegeix_seguiment(ruta="seguiment.txt"):
    if not os.path.exists(ruta):
        return set()
    with open(ruta, encoding="utf-8-sig") as f:
        linies = (l.split("#")[0].strip().lower() for l in f)
        return {l for l in linies if l}


def desa(db, datasets, seguits, avui=None):
    """Actualitza la taula i retorna les línies d'avís."""
    avui = avui or date.today().isoformat()
    if not datasets:
        raise ValueError("el catàleg ha arribat buit")
    abans = dict(db.execute("SELECT id, dades FROM portal"))
    avisos = []
    for d in datasets:
        nou = bool(abans) and d["id"] not in abans
        canviat = d["id"] in abans and d["dades"] > abans[d["id"]]
        seguit = d["id"] in seguits or d["categoria"].lower() in seguits
        if nou and ("nous" in seguits or seguit):
            avisos.append(f"- **Conjunt nou** ({d['categoria']}): [{d['nom']}]({d['url']})")
        elif canviat and seguit:
            avisos.append(f"- Actualitzat el {d['dades']}: [{d['nom']}]({d['url']})")
        db.execute(
            "INSERT INTO portal VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "nom=excluded.nom, categoria=excluded.categoria, dades=excluded.dades",
            (d["id"], d["nom"], d["categoria"], d["dades"], d["url"], avui if nou else None))
    db.commit()
    return avisos


def main():
    db = sqlite3.connect("dades.db")
    db.execute(ESQUEMA)
    try:
        datasets = cataleg()
        avisos = desa(db, datasets, llegeix_seguiment())
        print(f"OK     portal: {len(datasets)} conjunts, {len(avisos)} avisos")
    except Exception as e:
        print(f"ERROR  portal: {type(e).__name__}: {e}")
        with open("errors.txt", "a", encoding="utf-8") as f:
            f.write(f"\nportal ({type(e).__name__}: {e})"[:250])
        return 1
    finally:
        db.close()
    if avisos:
        with open("avis.md", "w", encoding="utf-8") as f:
            f.write("\n".join(avisos[:200]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
