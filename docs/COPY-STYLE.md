# Copy — regole del progetto

Vale per etichette UI, messaggi, documentazione e changelog. Il controllo automatico è
`tools/check_copy.py`; le eccezioni motivate vanno accanto alla stringa, non in un file nascosto.

## Regole

- Verbi concreti all'inizio dei pulsanti: "Scarica", "Rimuovi", "Riprendi", "Ferma".
- Dire il risultato, non l'emozione: "Libera 416 MB", non "Ottimizza il tuo spazio".
- Un errore dice cosa è successo e cosa fare: "Manca f0G48k.pth: premi Scarica".
- Numeri sempre verificabili; nessuna statistica inventata o arrotondata per fare scena.
- Niente parole di hype: rivoluzionario, potente, intuitivo, senza sforzo, all'avanguardia,
  definitivo, magico, next-gen, seamless, game-changer, unleash, delve.
- Niente finti contrasti ("Non è solo X, è Y"), domande retoriche, aperture tipo
  "Nel mondo di oggi" o "Sapevi che", chiusure "E questo è solo l'inizio".
- Niente emoji come titoli o elenchi; niente punti esclamativi a raffica.
- Italiano semplice; i termini tecnici restano in inglese solo se sono nomi reali
  (F0, RVMPE, checkpoint, batch, fine-tune).
- Se una frase non aggiunge un fatto, si taglia.

## Come si applica

- `tools/check_copy.py` controlla i cataloghi `locales/it.json` e `locales/en.json` e,
  con `--docs`, i documenti modificati; in CI gira sulle stringhe.
- Le vecchie stringhe già presenti sono controllate; se una regola trova un falso positivo
  si corregge la regola, non si aggiunge un'eccezione senza motivo.
- I testi presi dalle guide anti-slop sono stati riscritti e adattati all'italiano del
  progetto; le licenze delle fonti sono MIT tranne `Krirox/anti-ai-slop-skills` (usata
  solo come rubrica, nessun testo copiato).
