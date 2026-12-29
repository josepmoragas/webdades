"""Recull les fonts, desa l'històric a dades.db i anota novetats i revisions."""
import sqlite3
import sys
from datetime import date

from fonts import FONTS

ESQUEMA = """
CREATE TABLE IF NOT EXISTS series(
  id INTEGER PRIMARY KEY, grup TEXT, indicador TEXT, territori TEXT, nom TEXT,
  unitat TEXT, font TEXT, url TEXT, tema TEXT, UNIQUE(indicador, territori));
CREATE TABLE IF NOT EXISTS territoris(codi TEXT PRIMARY KEY, nom TEXT, nivell TEXT);
CREATE TABLE IF NOT EXISTS valors(
  serie INTEGER, periode TEXT, valor REAL, PRIMARY KEY(serie, periode)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS novetats(
  data TEXT, tipus TEXT, grup TEXT, indicador TEXT, territori TEXT,
  periode TEXT, abans REAL, ara REAL);
"""


def desa(db, grup, observacions, avui=None):
    avui = avui or date.today().isoformat()
    if not observacions:
        raise ValueError("la font no ha retornat cap dada (potser ha canviat el format)")
    primera = not db.execute("SELECT 1 FROM series WHERE grup=? LIMIT 1", (grup,)).fetchone()
    coneguts = set(db.execute(
        "SELECT DISTINCT s.indicador, v.periode FROM valors v JOIN series s ON s.id=v.serie "
        "WHERE s.grup=?", (grup,)))
    ids = {(i, t): n for n, i, t in db.execute("SELECT id, indicador, territori FROM series")}
    nous = set()
    for o in observacions:
        clau = (o["indicador"], o["territori"])
        if clau not in ids:
            ids[clau] = db.execute(
                "INSERT INTO series(grup,indicador,territori,nom,unitat,font,url,tema) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (grup, o["indicador"], o["territori"], o["nom"], o["unitat"], o["font"],
                 o["url"], o["tema"])).lastrowid
            db.execute("INSERT OR IGNORE INTO territoris VALUES(?,?,?)",
                       (o["territori"], o["territori_nom"], o["nivell"]))
        sid = ids[clau]
        abans = db.execute("SELECT valor FROM valors WHERE serie=? AND periode=?",
                           (sid, o["periode"])).fetchone()
        if abans and abans[0] == o["valor"]:
            continue
        db.execute("INSERT OR REPLACE INTO valors VALUES(?,?,?)",
                   (sid, o["periode"], o["valor"]))
        if primera:
            continue
        if abans:
            db.execute("INSERT INTO novetats VALUES(?,?,?,?,?,?,?,?)",
                       (avui, "revisió", grup, o["nom"], o["territori"], o["periode"],
                        abans[0], o["valor"]))
        elif (o["indicador"], o["periode"]) not in coneguts:
            nous.add((o["nom"], o["periode"]))
    for nom, periode in sorted(nous):
        db.execute("INSERT INTO novetats VALUES(?,?,?,?,?,?,?,?)",
                   (avui, "període nou", grup, nom, None, periode, None, None))
    db.commit()


def main(ruta="dades.db"):
    db = sqlite3.connect(ruta)
    db.executescript(ESQUEMA)
    errors = []
    for grup, funcio in FONTS.items():
        try:
            dades = funcio()
            desa(db, grup, dades)
            print(f"OK     {grup}: {len(dades)} dades llegides")
        except Exception as e:
            db.rollback()
            errors.append(f"{grup} ({type(e).__name__}: {e})"[:250].replace("\n", " "))
            print(f"ERROR  {grup}: {type(e).__name__}: {e}")
    db.close()
    with open("errors.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
