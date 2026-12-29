# Observatori de dades: habitatge (primera versió)

Cada matí recull quatre conjunts de dades, en desa l'històric i publica una web.
No fa servir cap model d'IA ni cap servei de pagament.

| Conjunt | Origen | Detall |
|---|---|---|
| Habitatges iniciats i acabats | Transparència Catalunya (j8h8-vxug) | trimestral, municipis i Catalunya |
| Lloguer mitjà i contractes | Transparència Catalunya (qww9-bvhh, Incasòl) | municipis |
| Índex de preus de l'habitatge | INE (taula 80270) | trimestral, Catalunya i Espanya |
| El municipi en xifres | Idescat (EMEX) | anual, municipis, comarques i Catalunya |

## Posada en marxa amb GitHub (gratis)

1. Crea un compte a github.com i un repositori nou **públic**. En un compte gratuït,
   així la publicació no té cost. Tot el que hi pugis serà visible.
2. Puja-hi els fitxers d'aquesta carpeta (*Add file > Upload files*).
3. La carpeta `.github` està oculta en molts ordinadors. Si no s'ha pujat, crea els dos
   fitxers amb *Add file > Create new file*, escrivint com a nom
   `.github/workflows/prova.yml` i `.github/workflows/diari.yml`, i enganxa-hi el contingut.
4. A *Settings > Pages*, a *Source*, tria **GitHub Actions**.
5. A la pestanya *Actions*, obre **Prova de connexió** i prem *Run workflow*.
   El resum de l'execució diu quines fonts responen.
6. Si les quatre primeres i la de l'INE responen, executa **Recollida diària**.
   L'adreça de la web surt al final de l'execució.

A partir d'aquí s'executa sola cada dia. GitHub pot endarrerir l'hora, i desactiva les
tasques programades d'un repositori públic després de 60 dies sense activitat
(el programa hi fa almenys un canvi al mes).

## Provar-ho al teu ordinador (Python 3.10 o posterior)

    python prova_connexio.py
    python recull.py
    python genera_web.py
    python -m http.server -d web

Després obre http://localhost:8000

## Abans de publicar una xifra

- Comprova-la a la font, amb l'enllaç de cada gràfic.
- Els totals de Catalunya d'obra nova són la suma dels municipis, feta pel programa.
- El lloguer d'Incasòl surt de les fiances registrades. Als municipis amb pocs
  contractes la renda no es publica.
- Compara sempre el mateix període de dos anys, i vigila les bases petites.
- La primera execució carrega l'històric. Les novetats i revisions s'anoten a partir
  de la segona.

## Afegir més fonts

A `fonts.py`, escriu una funció que retorni observacions amb `obs(...)` i afegeix-la a `FONTS`.
