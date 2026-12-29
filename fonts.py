"""Lectura de les fonts. Només fa servir la biblioteca estàndard de Python."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SOCRATA = "https://analisi.transparenciacatalunya.cat"
USER_AGENT = "observatori-dades/1.0 (periodisme de dades)"


def baixa(url, capcaleres=None, intents=3, espera=90):
    caps = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    caps.update(capcaleres or {})
    for i in range(intents):
        try:
            peticio = urllib.request.Request(url, headers=caps)
            with urllib.request.urlopen(peticio, timeout=espera) as r:
                return r.read()
        except Exception:
            if i == intents - 1:
                raise
            time.sleep(5 * (i + 1))


def baixa_json(url, capcaleres=None):
    return json.loads(baixa(url, capcaleres).decode("utf-8-sig"))


def socrata(dataset, pagina=50000):
    """Totes les files d'un dataset de Transparència Catalunya."""
    token = os.environ.get("SOCRATA_TOKEN")
    caps = {"X-App-Token": token} if token else {}
    files, inici = [], 0
    while True:
        q = urllib.parse.urlencode({"$limit": pagina, "$offset": inici, "$order": ":id"})
        lot = baixa_json(f"{SOCRATA}/resource/{dataset}.json?{q}", caps)
        files += lot
        if len(lot) < pagina:
            return files
        inici += pagina


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def codi_municipi(fila):
    idescat = str(fila.get("codi_idescat") or "")
    if len(idescat) == 6:
        return idescat[:5]
    return str(fila.get("codi_ine") or "").zfill(5)[:5]


def obs(indicador, nom, unitat, territori, territori_nom, nivell, periode, valor, font, url,
        tema="Habitatge"):
    return dict(indicador=indicador, nom=nom, unitat=unitat, territori=territori,
                territori_nom=territori_nom, nivell=nivell, periode=periode,
                valor=valor, font=font, url=url, tema=tema)


# --- Generalitat: habitatges iniciats i acabats ---------------------------
TRIMESTRES = {1: "gener_mar", 2: "abril_juny", 3: "juliol_setembre", 4: "octubre_desembre"}


def obra_nova(files=None):
    files = socrata("j8h8-vxug") if files is None else files
    font = "Generalitat: habitatges iniciats i acabats"
    url = f"{SOCRATA}/d/j8h8-vxug"
    totals = {}
    for f in files:
        for tipus in ("iniciats", "acabats"):
            for t, sufix in TRIMESTRES.items():
                v = num(f.get(f"{tipus}_{sufix}"))
                if v is not None:
                    clau = (tipus, str(f["any"])[:4], t)
                    totals[clau] = totals.get(clau, 0) + v
    # Un trimestre amb total zero a tot Catalunya encara no s'ha publicat.
    publicats = {k for k, v in totals.items() if v > 0}
    sortida = []
    for tipus, any_, t in sorted(publicats):
        sortida.append(obs(f"{tipus}_trim", f"Habitatges {tipus} (trimestre)", "habitatges",
                           "CAT", "Catalunya", "cat", f"{any_}-T{t}",
                           totals[(tipus, any_, t)], font + " (suma de municipis)", url))
    for f in files:
        any_ = str(f["any"])[:4]
        for tipus in ("iniciats", "acabats"):
            for t, sufix in TRIMESTRES.items():
                v = num(f.get(f"{tipus}_{sufix}"))
                if v is not None and (tipus, any_, t) in publicats:
                    sortida.append(obs(f"{tipus}_trim", f"Habitatges {tipus} (trimestre)",
                                       "habitatges", codi_municipi(f), f.get("municipi", "?"),
                                       "mun", f"{any_}-T{t}", v, font, url))
    comarques = {}
    for f in files:
        codi = str(f.get("codi_comarca_2023") or "")
        if not codi:
            continue
        any_ = str(f["any"])[:4]
        for tipus in ("iniciats", "acabats"):
            for t, sufix in TRIMESTRES.items():
                v = num(f.get(f"{tipus}_{sufix}"))
                if v is not None and (tipus, any_, t) in publicats:
                    clau = (codi.zfill(2), f.get("comarca_2023", codi), tipus, any_, t)
                    comarques[clau] = comarques.get(clau, 0) + v
    for (codi, nom_c, tipus, any_, t), v in sorted(comarques.items()):
        sortida.append(obs(f"{tipus}_trim", f"Habitatges {tipus} (trimestre)", "habitatges",
                           "C" + codi, nom_c, "com", f"{any_}-T{t}", v,
                           font + " (suma de municipis)", url))
    return sortida


# --- Generalitat (Incasòl): lloguer mitjà per municipi ---------------------
PERIODES_LLOGUER = {
    "gener-desembre": ("any", "any complet", ""),
    "gener-març": ("trim", "trimestre", "-T1"),
    "abril-juny": ("trim", "trimestre", "-T2"),
    "juliol-setembre": ("trim", "trimestre", "-T3"),
    "octubre-desembre": ("trim", "trimestre", "-T4"),
    "gener-juny": ("s1", "acumulat gener-juny", ""),
    "gener-setembre": ("s9", "acumulat gener-setembre", ""),
}


def lloguer(files=None):
    files = socrata("qww9-bvhh") if files is None else files
    font = "Generalitat (Incasòl): lloguer per municipi"
    url = f"{SOCRATA}/d/qww9-bvhh"
    sortida = []
    for f in files:
        p = PERIODES_LLOGUER.get(str(f.get("periode", "")).strip().lower())
        if not p:
            continue
        clau, etiqueta, sufix = p
        codi = str(f.get("codi_territorial", "")).zfill(5)
        periode = str(f["any"])[:4] + sufix
        for camp, ind, nom, unitat in (
                ("renda", "lloguer", "Lloguer mitjà", "€/mes"),
                ("habitatges", "contractes", "Contractes de lloguer", "contractes")):
            v = num(f.get(camp))
            if v is not None and v > 0:
                sortida.append(obs(f"{ind}_{clau}", f"{nom} ({etiqueta})", unitat, codi,
                                   f.get("nom_territori", "?"), "mun", periode, v, font, url))
    return sortida


# --- INE: índex de preus de l'habitatge ------------------------------------
INE_URL = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/80270?nult=80"


def ipv(series=None):
    series = baixa_json(INE_URL) if series is None else series
    url = "https://www.ine.es/jaxiT3/Tabla.htm?t=80270"
    parts = {"General": "general", "Vivienda nueva": "nou",
             "Vivienda segunda mano": "segona mà"}
    mesures = {"Índice": ("index", "Índex de preus de l'habitatge", "índex"),
               "Variación anual": ("var", "Variació anual del preu de compra", "%")}
    territoris = {"Cataluña": ("CAT", "Catalunya", "cat"), "Nacional": ("ES", "Espanya", "es")}
    sortida = []
    for s in series:
        trossos = [t.strip() for t in s["Nombre"].split(".") if t.strip()]
        if len(trossos) != 3:
            continue
        lloc, tipus, mesura = trossos
        if lloc not in territoris or tipus not in parts or mesura not in mesures:
            continue
        codi, nom_t, nivell = territoris[lloc]
        ind, nom, unitat = mesures[mesura]
        for d in s["Data"]:
            if d.get("Valor") is None:
                continue
            # La data de l'INE és la mitjanit local de l'inici del trimestre.
            data = datetime.fromtimestamp(d["Fecha"] / 1000, timezone.utc) + timedelta(days=1)
            periode = f"{data.year}-T{(data.month - 1) // 3 + 1}"
            sortida.append(obs(f"ipv_{ind}_{tipus}", f"{nom} ({parts[tipus]})", unitat, codi,
                               nom_t, nivell, periode, float(d["Valor"]), "INE: IPV", url))
    return sortida


# --- INE: atur (EPA) i preus (IPC) -----------------------------------------
INE = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA"
LLOCS = {"Cataluña": ("CAT", "Catalunya", "cat"), "Nacional": ("ES", "Espanya", "es"),
         "Total Nacional": ("ES", "Espanya", "es")}


def parts_nom(s):
    return [t.strip() for t in s["Nombre"].split(". ") if t.strip(" .")]


def atur_epa(series=None):
    series = baixa_json(f"{INE}/65334?nult=80") if series is None else series
    edats = {"Total": ("total", "total"), "Menores de 25 años": ("joves", "menors de 25 anys")}
    sortida = []
    for s in series:
        parts = [p.rstrip(". ") for p in parts_nom(s)]
        lloc = next((p for p in parts if p in LLOCS), None)
        edat = next((p for p in parts if p in edats), None)
        if not (lloc and edat and "Ambos sexos" in parts and "Tasa de paro de la población" in parts):
            continue
        codi, nom_t, nivell = LLOCS[lloc]
        clau, etiqueta = edats[edat]
        for d in s["Data"]:
            if d.get("Valor") is None:
                continue
            data = datetime.fromtimestamp(d["Fecha"] / 1000, timezone.utc) + timedelta(days=1)
            sortida.append(obs(f"epa_atur_{clau}", f"Taxa d'atur ({etiqueta})", "%", codi, nom_t,
                               nivell, f"{data.year}-T{(data.month - 1) // 3 + 1}",
                               float(d["Valor"]), "INE: EPA",
                               "https://www.ine.es/jaxiT3/Tabla.htm?t=65334", "Treball"))
    return sortida


def ipc(series=None):
    series = baixa_json(f"{INE}/76136?nult=150") if series is None else series
    grups = {"Índice general": ("general", "general"),
             "Alimentos y bebidas no alcohólicas": ("aliments", "aliments"),
             "Vivienda, agua, electricidad, gas y otros combustibles":
                 ("llar", "habitatge i subministraments"),
             "Transporte": ("transport", "transport")}
    sortida = []
    for s in series:
        parts = [p.rstrip(". ") for p in parts_nom(s)]
        if len(parts) != 3 or parts[2] != "Variación anual":
            continue
        lloc, grup = parts[0], parts[1]
        if lloc not in LLOCS or grup not in grups:
            continue
        codi, nom_t, nivell = LLOCS[lloc]
        clau, etiqueta = grups[grup]
        for d in s["Data"]:
            if d.get("Valor") is None:
                continue
            sortida.append(obs(f"ipc_{clau}", f"IPC, variació anual ({etiqueta})", "%", codi,
                               nom_t, nivell, f"{d['Anyo']}-{d['FK_Periodo']:02d}",
                               float(d["Valor"]), "INE: IPC",
                               "https://www.ine.es/jaxiT3/Tabla.htm?t=76136", "Preus"))
    return sortida


# --- Idescat: El municipi en xifres ----------------------------------------
EMEX_BASE = "https://api.idescat.cat/emex/v1/dades.json?lang=ca&i="
EMEX_URL = EMEX_BASE + "f406,f407,f14,f13"
# indicador d'Idescat: (clau, nom, unitat, tema). Com a màxim 5 per petició.
EMEX_NOMS = {
    "f406": ("emex_contractes", "Contractes de lloguer (Idescat)", "contractes", "Habitatge"),
    "f407": ("emex_lloguer", "Lloguer mitjà (Idescat)", "€/mes", "Habitatge"),
    "f14": ("emex_iniciats", "Habitatges iniciats (Idescat)", "habitatges", "Habitatge"),
    "f13": ("emex_hpo", "Iniciats de protecció oficial (Idescat)", "habitatges", "Habitatge"),
    "f308": ("emex_atur", "Atur registrat", "persones", "Treball"),
    "f377": ("emex_afiliats", "Afiliats a la Seguretat Social", "persones", "Treball"),
    "f376": ("emex_pensio", "Pensió contributiva mitjana", "€", "Treball"),
    "f321": ("emex_poblacio", "Població", "persones", "Població i renda"),
    "f184": ("emex_estrangers", "Població de nacionalitat estrangera", "persones",
             "Població i renda"),
    "f7": ("emex_rfdb", "Renda disponible de les llars per habitant", "€", "Població i renda"),
    "f10": ("emex_irpf", "Base imposable de l'IRPF per declarant", "€", "Població i renda"),
}


def periode_emex(r):
    """'11/2026' és mensual; '2025/26' i '2026 (p)' es redueixen a l'any."""
    r = str(r["content"] if isinstance(r, dict) else r)
    m = re.match(r"(\d{2})/(\d{4})", r)
    return f"{m[2]}-{m[1]}" if m else r[:4]


def llista(x):
    return x if isinstance(x, list) else [x]


def emex(dades=None, url_base=EMEX_URL):
    # Cada nivell es demana per separat: barrejats, la llista de valors no és uniforme.
    if dades is None:
        sortida = []
        for tipus in ("cat", "com", "mun"):
            try:
                sortida += emex(baixa_json(f"{url_base}&tipus={tipus}"))
            except Exception as e:
                raise RuntimeError(f"nivell {tipus}: {type(e).__name__}: {e}") from e
        return sortida
    # "cols" pot venir a l'arrel o dins de "fitxes".
    cols = dades.get("cols") or dades["fitxes"]["cols"]
    columnes = llista(cols["col"])
    sortida = []
    for ind in llista(dades["fitxes"]["indicadors"]["i"]):
        if ind["id"] not in EMEX_NOMS:
            continue
        codi_ind, nom, unitat, tema = EMEX_NOMS[ind["id"]]
        periode = periode_emex(ind["r"])
        valors = [x for x in re.split(r"[,\s]+", str(ind["v"]).strip()) if x]
        if len(valors) != len(columnes):
            raise ValueError(f"Idescat {ind['id']}: {len(valors)} valors per a "
                             f"{len(columnes)} territoris. Inici: {str(ind['v'])[:80]!r}")
        for col, brut in zip(columnes, valors):
            v = num(brut)
            # Un import de zero vol dir que no hi ha dada.
            if v is None or (unitat.startswith("€") and v == 0):
                continue
            ident, nom_t = str(col["id"]), col["content"]
            if str(col.get("scheme")) in ("ca", "cat") or nom_t == "Catalunya":
                codi, nivell = "CAT", "cat"
            elif len(ident) >= 5:
                codi, nivell = ident[:5], "mun"
            else:
                codi, nivell = "C" + ident, "com"
            sortida.append(obs(codi_ind, nom, unitat, codi, nom_t, nivell, periode, v,
                               "Idescat: El municipi en xifres",
                               "https://www.idescat.cat/emex/", tema))
    return sortida


def emex_treball():
    return emex(url_base=EMEX_BASE + "f308,f377,f376")


def emex_poblacio():
    return emex(url_base=EMEX_BASE + "f321,f184,f7,f10")


FONTS = {"obra_nova": obra_nova, "lloguer": lloguer, "ipv": ipv, "emex": emex,
         "atur_epa": atur_epa, "ipc": ipc, "emex_treball": emex_treball,
         "emex_poblacio": emex_poblacio}
