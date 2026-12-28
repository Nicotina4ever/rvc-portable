# Stile UI — regole del progetto

Regole adottate per RVC Portable, richiamate da `docs/COPY-STYLE.md`, `tools/check_copy.py`
e `tools/check_ui.py`. Sono riscritte per questo progetto; le fonti sono citate in fondo.

## Direzione

Console audio compatta per chi registra, addestra e monta. Non è una landing page e non deve
sembrarlo: niente hero, niente card promozionali, niente numeri inventati.

La palette viene dal logo (viola `#7531fe`, rosa `#e4469b`, sfumature `#b389ca`/`#bfa1fe`/
`#5b1c98`): le superfici sono viola scuro derivate dal logo nel tema scuro e lilla chiaro in
quello chiaro, mentre viola e rosa restano gli accenti di azione e stato. Il colore non è un
lavaggio su ogni controllo. I titoli usano Bricolage Grotesque (variabile, in `web/fonts/`),
il corpo resta in Segoe UI di sistema.

### Design Read (anti-slop)

Direzione: console audio desktop per chi registra, addestra e monta; linguaggio compatto e
utilitaristico, superfici viola scuro dal logo e accenti viola/rosa.

- Dial: **ENERGY 1 / RHYTHM 2 / MOTION 1**.
- Perché superfici dal logo ma non viola ovunque: il viola su ogni controllo rendeva la UI un
  template "purple-and-black"; ora le superfici derivano dal viola profondo del logo e il
  colore pieno resta su azione, stato e focus.
- Perché etichette in maiuscolo solo su badge/stati: le etichette comuni (`Progetto attivo`,
  `VRAM`, `GPU`) sono tornate in minuscolo naturale con l'iniziale maiuscola per leggibilità;
  le targhette di stato restano riconoscibili ma senza tutte le lettere maiuscole.
- Perché niente ombre/glow su card e bottoni: la gerarchia viene da bordo, contrasto e
  spaziatura; ombra solo su modali/toast.
- Perché la zona di caricamento è un nastro: il riquadro vuoto con icona incorniciata era un
  pattern generico; ora icona, istruzione e pulsante stanno su una riga compatta.

## Checklist prima di pubblicare una vista

1. Gerarchia: titolo, azione principale e contenuto si distinguono a colpo d'occhio.
2. Niente gradienti, glass, glow o ombre colored nuove; superfici piatte e bordi leggeri.
   L'header è solido con bordo: niente `backdrop-filter` sulla navigazione.
3. Stati coperti: vuoto, caricamento, errore, dato mancante, permesso/componente assente.
4. Nomi concreti e unità di misura (MB, secondi, epoche). I bottoni dicono cosa fanno.
5. Errore = causa + azione successiva. Nessun codice tecnico da solo.
6. Testo lungo e percorsi lunghi vanno a capo; nessun overflow orizzontale a 360 px.
7. Focus tastiera visibile, target almeno 36 px, contrasto AA verificato con
   `tools/check_ui.py --contrast`.
8. Icone dal set SVG esistente; niente emoji come icone o titoli.
9. Mobile: colonna singola, righe che vanno a capo, player e pulsanti non coprono il contenuto.
10. Cosa c'è qui che un'altra AI non avrebbe fatto? Se non c'è risposta, la vista è generica.
11. Raggio da controllo per bottoni e input (`--radius-sm`/`--radius-md`); la pillola resta per
    badge, stati e campi a scelta, non per tutta la navigazione.
12. Niente griglie identiche di tre card con icona in quadrato: il contenuto decide la griglia.

## Codice e commenti

- Commenti solo dove spiegano un perché o un vincolo; niente banner decorativi o emoji.
- Nomi espliciti, niente sigle incomprensibili.
- Le stringhe visibili stanno in `locales/it.json` e `locales/en.json`, mai nel JS.

## Palette e accessibilità

- Solo token in `web/css/tokens.css`; nessun colore esadecimale nei CSS delle viste.
- Il rosa `#e4469b` non è il colore del testo piccolo su fondo chiaro: usare `--accent-2`
  scuro nei testi, il rosa del logo per stati/grafici.
- Successo/errore/avviso mantengono i colori semantici; il colore non è l'unico segnale
  (aggiungere testo/badge).
- Ridurre il movimento: transizioni e animazioni si azzerano con `prefers-reduced-motion`.

## Fonti

- `misbahsy/anti-ai-slop` (MIT): gate su caratteri invisibili, frasi e cliché.
- `miqdadbadjuber/anti-slop` (MIT): filtro UI, accessibilità, mobile, commenti.
- `Krirox/anti-ai-slop-skills`: rubrica a 10 dimensioni usata come controllo preliminare.
- `jalaalrd/anti-ai-slop-writing` (MIT): lessico e schemi di scrittura.
- `Vanszs/AntiSlopUI` (MIT): contratto anti-slop UI (gate su vetro, pillole, gradient text,
  griglie di tre card, tipografia display) usato per il restyling 3.5.0. Il viola è ammesso
  come colore di marca perché deriva dal logo fornito; il resto della palette viene dai token.
