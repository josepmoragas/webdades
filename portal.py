"""Segueix les actualitzacions dels catàlegs de Transparència Catalunya i Open Data BCN."""
import os
import sqlite3
import sys
import urllib.parse
from datetime import date

from fonts import SOCRATA, baixa_json

DOMINI = "analisi.transparenciacatalunya.cat"
ESQUEMA = """CREATE TABLE IF NOT EXISTS portal(
  id TEXT PRIMARY KEY, nom TEXT, categoria TEXT, dades TEXT, url TEXT, nou TEXT)"""


def frequencia(r):
    """La freqüència que declara el departament que publica el conjunt."""
    for m in r.get("classification", {}).get("domain_metadata", []):
        if m.get("key", "").startswith("Freqüència-d'actualització"):
            return m.get("value") or "No declarada"
    return "No declarada"


def prepara(db):
    db.execute(ESQUEMA)
    if "frequencia" not in [c[1] for c in db.execute("PRAGMA table_info(portal)")]:
        db.execute("ALTER TABLE portal ADD COLUMN frequencia TEXT")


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
                "url": f"{SOCRATA}/d/{d['id']}", "frequencia": frequencia(r)})
        inici += 100
        if not resposta["results"] or inici >= resposta["resultSetSize"]:
            return datasets


BCN = "https://opendata-ajuntament.barcelona.cat/data"
FREQUENCIES_BCN = {"DIARIA": "Diària", "SETMANAL": "Setmanal", "MENSUAL": "Mensual",
                   "TRIMESTRAL": "Trimestral", "SEMESTRAL": "Semestral", "ANUAL": "Anual",
                   "PETICIO_NEGOCI": "A petició"}


def cataleg_bcn():
    datasets, inici = [], 0
    while True:
        q = urllib.parse.urlencode({"rows": 100, "start": inici, "sort": "name asc"})
        resposta = baixa_json(f"{BCN}/api/3/action/package_search?{q}")["result"]
        for d in resposta["results"]:
            titols = d.get("title_translated") or {}
            org = d.get("organization") or {}
            freq = str(d.get("frequency") or "")
            datasets.append({
                "id": f"bcn:{d['name']}", "nom": titols.get("ca") or d.get("title") or d["name"],
                "categoria": org.get("display_name") or org.get("title") or "Sense categoria",
                "dades": str(d.get("metadata_modified") or "")[:10],
                "url": f"{BCN}/ca/dataset/{d['name']}",
                "frequencia": FREQUENCIES_BCN.get(freq, freq.replace("_", " ").capitalize()
                                                  or "No declarada")})
        inici += 100
        if not resposta["results"] or inici >= resposta["count"]:
            return datasets


def llegeix_seguiment(ruta="seguiment.txt"):
    if not os.path.exists(ruta):
        return set()
    with open(ruta, encoding="utf-8-sig") as f:
        linies = (l.split("#")[0].strip().lower() for l in f)
        return {l for l in linies if l}


def desa(db, datasets, seguits, avui=None, prefix=""):
    """Actualitza la taula i retorna les línies d'avís."""
    avui = avui or date.today().isoformat()
    if not datasets:
        raise ValueError("el catàleg ha arribat buit")
    # Cada portal té la seva primera càrrega: aleshores no s'avisa de res.
    abans = {i: d for i, d in db.execute("SELECT id, dades FROM portal")
             if i.startswith("bcn:") == (prefix == "bcn:")}
    avisos = []
    for d in datasets:
        nou = bool(abans) and d["id"] not in abans
        canviat = d["id"] in abans and d["dades"] > abans[d["id"]]
        seguit = d["id"].lower() in seguits or (prefix + d["categoria"]).lower() in seguits
        if nou and ("nous" in seguits or seguit):
            avisos.append(f"- **Conjunt nou** ({d['categoria']}): [{d['nom']}]({d['url']})")
        elif canviat and seguit:
            avisos.append(f"- Actualitzat el {d['dades']}: [{d['nom']}]({d['url']})")
        db.execute(
            "INSERT INTO portal(id,nom,categoria,dades,url,nou,frequencia) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET nom=excluded.nom, categoria=excluded.categoria, "
            "dades=excluded.dades, frequencia=excluded.frequencia",
            (d["id"], d["nom"], d["categoria"], d["dades"], d["url"], avui if nou else None,
             d["frequencia"]))
    db.commit()
    return avisos


def main():
    db = sqlite3.connect("dades.db")
    prepara(db)
    seguits, avisos, errors = llegeix_seguiment(), [], []
    for nom, funcio, prefix in (("Transparència Catalunya", cataleg, ""),
                                ("Open Data BCN", cataleg_bcn, "bcn:")):
        try:
            datasets = funcio()
            nous = desa(db, datasets, seguits, prefix=prefix)
            if nous:
                avisos += [f"### {nom}", *nous[:100], ""]
            print(f"OK     {nom}: {len(datasets)} conjunts, {len(nous)} avisos")
        except Exception as e:
            db.rollback()
            errors.append(f"{nom} ({type(e).__name__}: {e})"[:250])
            print(f"ERROR  {errors[-1]}")
    db.close()
    if errors:
        with open("errors.txt", "a", encoding="utf-8") as f:
            f.write("".join("\n" + e for e in errors))
    if avisos:
        with open("avis.md", "w", encoding="utf-8") as f:
            f.write("\n".join(avisos) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
