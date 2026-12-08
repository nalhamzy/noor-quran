# Noor Al-Quran website (noor-web)

Static Arabic site for the Noor Al-Quran app: every verse with four tafsirs, related verses, sahih hadith
that quote it, its topics and words; topic pages; a knowledge map; Quran words; search across Quran,
tafsir and hadith; khatma tools. Hosted on Vercel from `public/` (no build step on Vercel).

    python -X utf8 tools/build.py            # rebuild public/ from the app's knowledge base
    NOOR_BASE=https://<host>/ python -X utf8 tools/build.py   # other address

- `tools/build.py` reads `apps/nabdquran/tool/kg/build/noor_kg.sqlite` and `assets/quran/quran_pages.json`
  in the studio monorepo. Every verse, tafsir passage and hadith is copied as stored; `check()` proves it.
- `src/`: CSS, JS and the English privacy/support pages, copied into `public/` by the build.
- `public/` is GENERATED. Edit `tools/` and `src/`, never `public/`.
- The old address (nalhamzy.github.io/nabdquran-web) forwards here page by page.
