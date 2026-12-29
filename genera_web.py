"""Converteix dades.db en una web estàtica dins la carpeta web/."""
import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone


def anterior(periode):
    """El mateix període de l'any anterior."""
    return str(int(periode[:4]) - 1) + periode[4:]


def series_de(db, indicador):
    """{territori: {periode: valor}} d'un indicador."""
    dades = {}
    for codi, periode, valor in db.execute(
            "SELECT s.territori,v.periode,v.valor FROM series s JOIN valors v ON v.serie=s.id "
            "WHERE s.indicador=?", (indicador,)):
        dades.setdefault(codi, {})[periode] = valor
    return dades


def fila(codi, territoris, valor, base, pes):
    nom, nivell = territoris[codi]
    return {"codi": codi, "nom": nom, "nivell": nivell, "valor": valor, "base": base,
            "pct": round((valor - base) / base * 100, 1) if base else None, "pes": pes}


def ranquing_lloguer(db, territoris, clau, titol):
    renda, contractes = series_de(db, f"lloguer_{clau}"), series_de(db, f"contractes_{clau}")
    periodes = [p for s in renda.values() for p in s]
    if not periodes:
        return None
    ara = max(periodes)
    abans = anterior(ara)
    files = []
    for codi, s in renda.items():
        if ara in s and abans in s and territoris[codi][1] == "mun":
            c = contractes.get(codi, {})
            files.append(fila(codi, territoris, s[ara], s[abans],
                              min(c.get(ara, 0), c.get(abans, 0))))
    return {"titol": titol, "periode": ara, "periode_base": abans, "unitat": "€/mes",
            "pes": "Mínim de contractes a cada període", "volum": False, "files": files}


def ranquing_obra(db, territoris, tipus):
    """Suma dels darrers quatre trimestres publicats contra els quatre anteriors."""
    dades = series_de(db, f"{tipus}_trim")
    periodes = sorted({p for s in dades.values() for p in s})[-4:]
    if len(periodes) < 4:
        return None
    previs = [anterior(p) for p in periodes]
    files = []
    for codi, s in dades.items():
        if territoris[codi][1] in ("mun", "com") and all(p in s for p in periodes + previs):
            valor, base = sum(s[p] for p in periodes), sum(s[p] for p in previs)
            files.append(fila(codi, territoris, valor, base, base))
    return {"titol": f"Habitatges {tipus}", "periode": f"{periodes[0]} a {periodes[-1]}",
            "periode_base": f"{previs[0]} a {previs[-1]}", "unitat": "habitatges",
            "pes": "Mínim d'habitatges al període anterior", "volum": True, "files": files}


def ranquings(db):
    territoris = {c: (n, niv) for c, n, niv in db.execute("SELECT codi,nom,nivell FROM territoris")}
    taules = [ranquing_obra(db, territoris, "iniciats"), ranquing_obra(db, territoris, "acabats"),
              ranquing_lloguer(db, territoris, "any", "Lloguer mitjà, any complet")]
    complet = taules[-1]["periode"] if taules[-1] else ""
    # Els acumulats només aporten res si són més recents que el darrer any complet.
    for clau, mesos in (("s9", "gener-setembre"), ("s1", "gener-juny")):
        t = ranquing_lloguer(db, territoris, clau, f"Lloguer mitjà, {mesos}")
        if t and t["periode"] > complet:
            taules.append(t)
    t = ranquing_lloguer(db, territoris, "trim", "Lloguer mitjà, darrer trimestre")
    if t:
        taules.append(t)
    return [t for t in taules if t and t["files"]]


def resum_diari(db, dies=7):
    """Què ha canviat cada dia, agrupat per indicador."""
    resum = {}
    for data, tipus, indicador, periode, n, abans, ara, codi in db.execute(
            "SELECT data,tipus,indicador,periode,COUNT(*),MAX(abans),MAX(ara),MAX(territori) "
            "FROM novetats WHERE data IN (SELECT DISTINCT data FROM novetats "
            "ORDER BY data DESC LIMIT ?) GROUP BY data,tipus,indicador,periode "
            "ORDER BY data DESC, tipus, indicador, periode DESC", (dies,)):
        item = {"tipus": tipus, "indicador": indicador, "periode": periode, "n": n}
        # La xifra de referència és la de Catalunya, si en té.
        cat = db.execute(
            "SELECT v.valor,s.unitat FROM series s JOIN valors v ON v.serie=s.id "
            "WHERE s.nom=? AND s.territori='CAT' AND v.periode=?", (indicador, periode)).fetchone()
        if cat:
            item["valor"], item["unitat"] = cat
        if tipus == "revisió" and n == 1:
            nom = db.execute("SELECT nom FROM territoris WHERE codi=?", (codi,)).fetchone()
            item.update(abans=abans, ara=ara, territori=nom[0] if nom else codi)
        resum.setdefault(data, []).append(item)
    return [{"data": d, "items": i} for d, i in resum.items()]


def escriu(ruta, contingut):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(contingut, f, ensure_ascii=False, separators=(",", ":"))


def main(ruta="dades.db", desti="web"):
    db = sqlite3.connect(ruta)
    os.makedirs(f"{desti}/dades", exist_ok=True)
    shutil.copy("plantilla.html", f"{desti}/index.html")
    territoris = []
    for codi, nom, nivell in db.execute("SELECT codi,nom,nivell FROM territoris ORDER BY nom"):
        series = []
        for sid, nom_s, unitat, font, url, tema in db.execute(
                "SELECT id,nom,unitat,font,url,tema FROM series WHERE territori=? "
                "ORDER BY tema, nom", (codi,)).fetchall():
            punts = db.execute("SELECT periode,valor FROM valors WHERE serie=? ORDER BY periode",
                               (sid,)).fetchall()
            series.append({"nom": nom_s, "unitat": unitat, "font": font, "url": url,
                           "tema": tema, "punts": punts})
        escriu(f"{desti}/dades/{codi}.json", series)
        territoris.append({"codi": codi, "nom": nom, "nivell": nivell})
    ultimes = [{"indicador": n, "font": f, "periode": p} for n, f, p in db.execute(
        "SELECT s.nom, s.font, MAX(v.periode) FROM series s JOIN valors v ON v.serie=s.id "
        "GROUP BY s.grup, s.nom ORDER BY MAX(v.periode) DESC, s.nom")]
    escriu(f"{desti}/ranquing.json", ranquings(db))
    portal = []
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='portal'").fetchone():
        cursor = db.execute("SELECT * FROM portal ORDER BY dades DESC, nom")
        columnes = [c[0] for c in cursor.description]
        portal = [dict(zip(columnes, f)) for f in cursor]
    escriu(f"{desti}/portal.json", portal)
    errors = []
    if os.path.exists("errors.txt"):
        with open("errors.txt", encoding="utf-8") as f:
            errors = f.read().splitlines()
    escriu(f"{desti}/index.json", {
        "actualitzat": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "errors": errors, "territoris": territoris, "resum": resum_diari(db), "ultimes": ultimes})
    db.close()
    print(f"Web generada a {desti}/ ({len(territoris)} territoris)")


if __name__ == "__main__":
    main()
