# Orbit Live – wx.bin (förberedd väderfil)

Ett schemalagt jobb (GitHub Actions, gratis) hämtar temperatur och nederbörd ur NOAA:s GFS-modell varje timme, packar dem till en liten fil
(cirka 500 kB, mindre med komprimering) och publicerar den på GitHub Pages. Appen läser den i stället för flera MB text från NOMADS.
GitHub Pages skickar rätt CORS-huvud, så det fungerar i webbläsare, i Android-appen och på Windows.

## Installera
1. Skapa ett **publikt** repo på GitHub, till exempel `orbit-wx`, och lägg in `build_wx.py` och mappen `.github` (med `workflows/wx.yml`).
2. Repo → **Settings → Pages → Source: GitHub Actions**.
3. Repo → **Actions → Bygg wx.bin → Run workflow**. Första körningen tar någon minut.
4. Filen ligger då på `https://DITTNAMN.github.io/orbit-wx/wx.bin`.

## Koppla appen
- Webbläsaren (test): öppna `https://nellieo.com/orbit/app/?wx=https://DITTNAMN.github.io/orbit-wx/wx.bin` en gång (adressen sparas).
- Android och hemsidan: sätt `var WX_DEFAULT='https://DITTNAMN.github.io/orbit-wx/wx.bin';` i `index.html` och bygg om.
- I Live calibration visas raden `wx.bin: …` och under "Active data" står `temperature NOAA GFS 0.5° (wx.bin run …)`.
- Rensa: `?wx=off`.

## Data
NOAA GFS är öppna data (public domain), via NOAA:s Open Data på AWS. Jobbet hämtar bara fälten TMP 2 m och PRATE ur .idx-filen med HTTP Range,
så varje körning laddar ner några hundra kB. Källan anges i appens Data sources.
