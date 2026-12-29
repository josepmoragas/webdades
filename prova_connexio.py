"""Crida cada font i diu quines responen. Escriu informe_connexio.md."""
import os
import urllib.parse
from datetime import date

from fonts import EMEX_URL, INE_URL, SOCRATA, baixa

SPARQL = "https://datos.gob.es/virtuoso/sparql?" + urllib.parse.urlencode(
    {"query": "SELECT ?s WHERE { ?s a <http://www.w3.org/ns/dcat#Dataset> } LIMIT 1",
     "format": "application/sparql-results+json"})

PROVES = [
    ("Transparència Catalunya: obra nova", f"{SOCRATA}/resource/j8h8-vxug.json?$limit=1"),
    ("Transparència Catalunya: lloguer", f"{SOCRATA}/resource/qww9-bvhh.json?$limit=1"),
    ("Idescat: taules v2", "https://api.idescat.cat/taules/v2?lang=ca"),
    ("Idescat: municipi en xifres", EMEX_URL),
    ("INE: preus de l'habitatge", INE_URL.replace("nult=80", "nult=1")),
    ("Open Data BCN", "https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_list"),
    ("datos.gob.es: REST", "https://datos.gob.es/apidata/catalog/dataset?_pageSize=1"),
    ("datos.gob.es: SPARQL", SPARQL),
    ("BOE: sumari", "https://www.boe.es/datosabiertos/api/boe/sumario/20261228"),
    ("DataCite (CSUC)", "https://api.datacite.org/dois?prefix=10.34810&sort=-created&page[size]=1"),
    ("Crossref (J. Urban Economics)",
     "https://api.crossref.org/journals/0094-1190/works?sort=created&order=desc&rows=1"),
    ("Eurostat", "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
                 "nama_10_gdp?geo=ES&unit=CP_MEUR&na_item=B1GQ&lastTimePeriod=1"),
    ("CIDO (només la web)", "https://cido.diba.cat/"),
    ("Banco de España (només la web)", "https://www.bde.es/"),
    ("Parlament (només la web)", "https://www.parlament.cat/"),
]


def main():
    linies = [f"# Prova de connexió, {date.today():%d/%m/%Y}", "",
              "| Font | Resultat | Detall |", "|---|---|---|"]
    for nom, url in PROVES:
        try:
            cos = baixa(url, {"Accept": "*/*"}, intents=1, espera=60)
            resultat, detall = ("Respon", f"{len(cos)} bytes") if cos else ("Buit", "")
        except Exception as e:
            resultat, detall = "Falla", f"{type(e).__name__}: {e}".replace("|", "/")[:150]
        print(f"{resultat:7} {nom}  {detall}")
        linies.append(f"| [{nom}]({url.replace('(', '%28').replace(')', '%29').replace(' ', '%20')}) "
                      f"| {resultat} | {detall} |")
    linies += ["", "AEMET no es prova perquè demana una clau."]
    text = "\n".join(linies) + "\n"
    with open("informe_connexio.md", "w", encoding="utf-8") as f:
        f.write(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
