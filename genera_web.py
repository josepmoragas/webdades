"""Converteix dades.db en una web estàtica dins la carpeta web/."""
import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone


def anterior(periode):
    """El mateix període de l'any anterior."""
    return str(int(periode[:4]) - 1) + periode[4:]


def variacio(punts, unitat):
    if unitat == "%" or not punts:
        return None
    ultim, valor = punts[-1]
    base = dict(punts).get(anterior(ultim))
    if not base:
        return None
    return {"pct": round((valor - base) / base * 100, 1), "base": base,
            "periode_base": anterior(ultim),
            "base_petita": unitat in ("habitatges", "contractes") and base < 20}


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
                "ORDER BY nom", (codi,)).fetchall():
            punts = db.execute("SELECT periode,valor FROM valors WHERE serie=? ORDER BY periode",
                               (sid,)).fetchall()
            series.append({"nom": nom_s, "unitat": unitat, "font": font, "url": url,
                           "tema": tema, "punts": punts, "variacio": variacio(punts, unitat)})
        escriu(f"{desti}/dades/{codi}.json", series)
        territoris.append({"codi": codi, "nom": nom, "nivell": nivell})
    noms = {t["codi"]: t["nom"] for t in territoris}
    novetats = [dict(zip(("data", "tipus", "indicador", "territori", "periode", "abans", "ara"),
                         (d, t, i, noms.get(c, c), p, a, b)))
                for d, t, i, c, p, a, b in db.execute(
                    "SELECT data,tipus,indicador,territori,periode,abans,ara FROM novetats "
                    "ORDER BY data DESC, rowid DESC LIMIT 100")]
    errors = []
    if os.path.exists("errors.txt"):
        with open("errors.txt", encoding="utf-8") as f:
            errors = f.read().split()
    escriu(f"{desti}/index.json", {
        "actualitzat": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "errors": errors, "territoris": territoris, "novetats": novetats})
    db.close()
    print(f"Web generada a {desti}/ ({len(territoris)} territoris)")


if __name__ == "__main__":
    main()
