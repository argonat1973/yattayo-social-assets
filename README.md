# yattayo-social-assets

Card tipografiche generate automaticamente per i post social di Yattayo AI (yattayo.ai).

- `yattayo_card.py` — generatore (Pillow), formato 1080x1350 JPEG, temi `violet`, `light`, `orange`, `dark`; layout `classic`, `split`, `steps`, `quote`, `bigword`; parole chiave evidenziabili con `*asterischi*` e illustrazioni `--art` (phone, chart, browser, calendar, chat, sparkles) da `card_art.py` (vedi `python3 yattayo_card.py -h`)
- `tools/meta_api.py` — client Graph API Meta (pubblicazione FB/IG, commenti, metriche); il token è fornito dal proxy dell'ambiente, mai nel codice
- `fonts/` — Sora e DM Sans (SIL Open Font License, vedi file OFL)
- `cards/AAAA/MM/` — card pubblicate, servite via raw.githubusercontent.com

Esempio:
```
python3 yattayo_card.py --fonts fonts --out cards/2026/11/2026-11-10.jpg \
  --theme violet --kicker "Per PMI" --title "..." --subtitle "..." --cta "Prova gratis su yattayo.ai"
```
