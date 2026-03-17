# AI-Ombudsman

**Kuntien tekoalytoiminnan avoimuustyokalu**

AI-Ombudsman auttaa kuntalaisia ymmartamaan, milloin ja miten tekoalya kaytetaan kunnallisessa paatoksenteossa. Tyokalu toteuttaa EU:n tekoalyasetuksen (EU AI Act) keskeisia velvoitteita lapinakykyisyyden, vastuullisuuden ja kuntalaisten oikeuksien turvaamiseksi.

> For technical documentation in English: [README.md](README.md)

---

## Mita tyokalu tekee kuntalaiselle

- **Selaa rekisteria** — Katso kaikki kuntasi kayttamat tekoalyjarjestelmat
- **Ymmarrettavat selitykset** — Lue selkokielella, mita jarjestelma tekee ja miten se voi vaikuttaa sinuun
- **Perusoikeusvaikutusten arvioinnit** — Tutustu korkeariskisten jarjestelmien FRIA-arviointeihin (Art. 27)
- **Valituksen tekeminen** — Ilmoita huolistasi tekoalyavusteiseen paatoksentekoon liittyen (Art. 86)
- **Automaattinen ohjaus** — Valituksesi ohjataan automaattisesti oikealle viranomaiselle

---

## Mita tyokalu tekee kunnalle

EU:n tekoalyasetus (Asetus 2024/1689) astui voimaan **1.8.2024**. Julkisen sektorin tekoalyjarjestelmia koskevat velvoitteet tulevat voimaan **2.8.2026**. Kunnan on:

- Rekisteroitava kayttamansa tekoalyjarjestelmat julkiseen rekisteriin (Art. 49)
- Tehtava perusoikeusvaikutusten arviointi korkeariskisista jarjestelmista (Art. 27)
- Varmistettava lapinakykyisyys paatoksista koskeville henkiloille (Art. 13)
- Yllapidettava ihmisvalvontaa (Art. 14)
- Taattava kuntalaisille oikeus saada selitys tekoalyavusteisesta paatoksesta (Art. 86)

AI-Ombudsman tarjoaa yhtenaiseen alustan nama velvoitteet taytta.

---

## Aloita nopeasti

### Kehitysymparisto

```bash
# Kloonaa projekti
git clone https://github.com/your-org/ai-ombudsman.git
cd ai-ombudsman
cp .env.example .env

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Frontend (uudessa terminaalissa)
cd frontend
npm install
npm run dev
```

### Docker

```bash
cp .env.example .env
# Muuta ainakin ADMIN_API_KEY
docker compose up
```

Kayttoliittyma: http://localhost:3000 — Rajapinta: http://localhost:8000

---

## Tekninen yhteenveto

- **Frontend**: React 19, TypeScript, TailwindCSS
- **Backend**: Python 3.12, FastAPI, asynkroninen SQLAlchemy
- **Tietokanta**: SQLite (kehitys) / PostgreSQL (tuotanto)
- **Tekoalymalli**: Vaihdettava — Ollama (lokaali, tietosuojaystav.), OpenAI-yhteensopiva API tai mallipohjainen (ei vaadi tekoalya)
- **Kielet**: suomi, englanti, ruotsi (laajennettavissa)

---

## Monikunta-tuki

Jarjestelma tukee useiden kuntien rinnakkaista kayttoa. Jokainen kunta hallinnoi omaa rekisteriaan, ohjausasetuksiaan ja FRIA-arviointejaan itsenaisesti.

---

## EU:n tekoalyasetuksen kattavuus

| Artikla | Velvoite | Toteutus |
|---------|---------|----------|
| Art. 13 | Lapinakykyisyys | Selkokieliset jarjestelmaselitykset |
| Art. 14 | Ihmisvalvonta | Dokumentoidut valvontatoimenpiteet |
| Art. 27 | FRIA | Perusoikeusvaikutusten arviointityo |
| Art. 49 | Rekisterointi | Julkinen tekoalyrekisteri |
| Art. 50 | Ilmoittaminen | Kuntalainen saa tiedon tekoalyn kaytosta |
| Art. 86 | Selitysoikeus | Chat-rajapinta ja valituslomake |

---

## Lisenssi

EUPL-1.2 (European Union Public Licence). Suositeltu lisenssi EU:n julkisen sektorin ohjelmistoille.

---

## Kiitokset

Kehitetty osana [Tampereen kaupungin tekoalyohjelmaa](https://tampere.fi/kaupunki-ja-paatoksenteko/kaupungin-strategia-ja-kehittaminen/tekoaly).

Inspiraationa: Amsterdamin algoritmirekisteri ja Helsingin tekoalyrekisteri.
