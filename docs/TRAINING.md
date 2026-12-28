# Addestramento modelli RVC

RVC Portable può **creare** un modello `.pth` + indice `.index` partendo da un dataset
audio, usando la stessa pipeline di RVC (RVC1006Nvidia, licenza MIT, adattata al runtime
portatile). Non serve installare RVC a parte.

> Il training richiede una **GPU NVIDIA** con almeno 4 GB di VRAM e ~2 GB liberi su disco.
> Su macOS il training parte ma gira su CPU: è lentissimo, quindi è sconsigliato.
> Su Linux con `--profile cuda118` funziona come su Windows.

## 1. Preparare il dataset

Requisiti qualitativi:

| Voce | Consigliato |
|---|---|
| Durata totale | 15–30 minuti (minimo 8) |
| Formato | WAV 44.1/48 kHz, oppure MP3/M4A di buona qualità |
| Contenuto | Solo la voce da clonare, senza musica o rumore di fondo |
| Pulizia | Tagliare silenzi lunghi, respiri forti, frasi sovrapposte |
| File | Il nome non conta; il dataset può essere una cartella o uno ZIP |

La cartella `Modelli/Dataset_Spot_Locali` è un esempio reale di spot già montati: va bene
come base, ma prima del training conviene togliere musica e jingle. Metodo e strumento:
**[DATASET.md](DATASET.md)** (`tools/curate_dataset.py`).

## 2. Avviare l'addestramento

1. Apri l'app e vai su **Addestramento**.
2. Scegli la cartella (o lo ZIP) del dataset con **Cartella** / **ZIP**.
3. Premi **Analizza dataset**: vedrai file validi, durata totale, sample rate e avvisi.
4. Dai un **nome** al modello (diventa il nome del `.pth` in `Modelli/`).
5. Scegli un preset:
   - **Veloce** — 120 epoche, per prove;
   - **Bilanciato** — 250 epoche, uso normale;
   - **Qualità** — 400 epoche, dataset lunghi e puliti.
6. **Avvia training**.

Il job passa da questi stadi (visibili nella card di avanzamento):

| Stadio | Cosa fa |
|---|---|
| Preparazione dataset | copia gli audio e valida durata/leggibilità |
| Verifica pesi base | controlla `hubert_base.pt`, `rmvpe.pt` e i pre-addestrati G/D |
| Taglio e ricampionamento | slice da ~3,7 s, normalizzazione, 16 kHz per le feature |
| Estrazione F0 | RMVPE (consigliato) o Parselmouth (pm) |
| Estrazione feature HuBERT | 768 dimensioni per RVC v2 (256 per v1) |
| Training | GAN generatore/discriminatore con i pesi pre-addestrati |
| Indice FAISS | crea l'indice per il retrieval (index rate) |
| Salvataggio | copia `.pth` e `.index` in `Modelli/` |

Alla fine il modello è già selezionabile in **Configurazione** e nella conversione.
Il pulsante **Prova il modello** accoda una conversione di test.

## 3. Parametri avanzati

| Parametro | Default | Note |
|---|---|---|
| Sample rate | 48 kHz | 40 kHz usa la famiglia v1; 32 kHz per voci molto basse |
| Versione | v2 | v1 solo per compatibilità con modelli vecchi |
| F0 | attivo | migliora canto e intonazione; disattivalo solo per parlato piatto |
| Metodo F0 | rmvpe | `pm` è più veloce ma meno preciso |
| Epoche | 250 | più epoche = più definizione, ma rischio overfitting |
| Batch size | 6 | abbassalo se va in OOM (4 o 2) |
| Salva ogni | 20 | crea checkpoint intermedi |

I file intermedi restano in `data/training/jobs/<id>/`; puoi riprendere un job fallito con
**Riprendi** o eliminarlo con **Elimina**.

## 4. Dove finiscono i file

```
data/training/
├─ assets/pretrained_v2/     # G/D pre-addestrati (scaricati una volta)
├─ jobs/<id>/dataset/raw/    # copia del dataset
├─ jobs/<id>/logs/<nome>/    # feature, checkpoint, config
└─ jobs/<id>/weights/        # .pth prodotti dal training
Modelli/
├─ <nome>.pth
└─ added_IVF..._<nome>_v2.index
```

I pesi pre-addestrati G/D vengono cercati in: cartella configurata, `data/training/assets`,
installazioni RVC locali note (`D:\AI\RVC1006Nvidia\assets`, `K:\AI\ultimate-rvc\...`).
Se mancano e il download è abilitato, vengono scaricati da HuggingFace
(`lj1995/VoiceConversionWebUI`).

## 5. Consigli sulla qualità

- **Dataset pulito batte qualsiasi parametro.** Rumore, musica e riverbero entrano nel modello.
- 15–30 minuti di parlato **variato** (frasi diverse, non la stessa frase ripetuta).
- Se la voce esce "chiusa" o metallica: abbassa `index_rate` (0.2–0.3), alza `protect`
  (0.33–0.5), prova `formant` +1/+2 in **Voce → Parametri**.
- Se il modello "inventa" pronuncia: dataset troppo corto o troppo uniforme; aggiungi materiale.
- Il modello definitivo va testato su una frase **mai vista** durante il training.

## 6. Riferimenti tecnici

- Codice vendorizzato in `app/training/vendor/rvc/` (fork MIT di RVC1006Nvidia, con patch
  documentate in `NOTICE.md`).
- HuBERT: `models/rvc312-base/hubert_base/` (Transformers, stesso usato dall'inferenza RVC 3.12).
- F0: `models/rvc312-base/rmvpe/rmvpe.pt`.
- Il training richiede i pacchetti di `requirements/training.txt` (`matplotlib`)
  e i pesi `training-pretrained-v2-48k`: se hai installato con `--no-training`, rilancia
  `tools/bootstrap.py --install` (senza il flag) e scarica i pesi dalla vista **Spazio e
  manutenzione** o da `tools/install_components.py --component training-pretrained-v2-48k`.
- Il training gira in processi separati: un crash non blocca l'app.
- Mentre il training è attivo, la coda di conversione viene messa in pausa per evitare OOM.


## 7. Checkpoint, confronto e rifinitura

- **Backup**: prima di sovrascrivere un modello in `Modelli/`, il vecchio `.pth` viene copiato in
  `Modelli/backups/<nome>_<data>.pth`. Anche il fine-tune salva sempre una copia del modello di
  partenza.
- **Confronto checkpoint**: a fine training i `.pth` salvati (uno ogni `Salva ogni N epoche`)
  vengono provati su un campione di 10 s con due passate; la UI mostra il punteggio e il
  **migliore diventa il modello finale**.
- **Campione di test**: scegli un file di `validation/` (o un audio di ~10 s mai usato nel training)
  nel campo "Campione di test": serve a confrontare i checkpoint in modo onesto.
- **Rifinitura**: il campo "Rifinisci un modello esistente" parte da un `.pth` già addestrato.
  Usa **10–50 epoche**, lo stesso sample rate/versione del modello e un dataset pulito; troppe
  epoche rischiano di dimenticare la voce originale (catastrophic forgetting).
- **Un solo training alla volta**: il backend rifiuta un secondo job finché il primo è in corso o
  in coda. Annulla o attendi prima di avviarne un altro.
- **Riprendere/continuare**: "Riprendi" sui job annullati/falliti riparte dallo stadio rimasto;
  "Continua training" sui job completati chiede quante epoche aggiungere e riparte dall'ultimo
  checkpoint. Entrambi richiedono la cache del job (se l'hai pulita, il bottone avvisa che serve
  un nuovo job o il fine-tune dal modello).

## 8. Pulire la cache di un training

Nella card del job (o con **"Pulisci cache job chiusi"**) puoi eliminare i file temporanei:
dataset copiato, feature `0_gt_wavs`/`1_16k_wavs`/`2a_f0`/`2b-f0nsf`/`3_feature*`, checkpoint
intermedi, cartella `eval/` e output temporanei. Restano il log e il modello finale in `Modelli/`.

Dopo la pulizia il job **non è più riprendibile** senza rifare il training: è il compromesso per
tenere la cartella ordinata. L'operazione chiede conferma e mostra quanti MB ha liberato.

## Auto-stop overtraining

Default: attivo. Ogni epoca calcola la loss media di generatore e discriminatore; il modello
migliore viene salvato in `logs/<exp>/best/G_best.pth`. Il training si ferma quando il
generatore non migliora di 0,004 per `auto_stop_patience` epoche (default 50) o il
discriminatore per il doppio. Il log mostra `RVC_OVERTRAIN` e `RVC_AUTOSTOP`; il modello
finale è il migliore, poi il confronto checkpoint sceglie in base all'ascolto.
«Continua training» azzera il conteggio e conserva l'ultimo checkpoint. I pesi base sono
inclusi nel setup v2 48 kHz; per i nuovi training sono supportati solo v2 a 48 kHz. Vedi [COMPONENTS.md](COMPONENTS.md).

## Batch automatico

Attivo di default: il batch viene scelto dalla VRAM e dal preset (8 GB = 8/6/4 per
Veloce/Bilanciato/Qualità; meno VRAM scende, più VRAM sale fino a un tetto). Prima del
training il motore RVC viene scaricato per liberare memoria. Disattiva l'interruttore per
inserire un valore manuale.

## Test automatico e verifica reale (28/12/2026)

- A fine training i checkpoint salvati ogni `Salva ogni N epoche` vengono provati
  automaticamente sul **campione di test** con due passate di conversione; il punteggio
  confronta F0, brillantezza, voce e clipping e il migliore diventa il modello finale.
- **Test Nicola** (dataset `Modelli/Dataset_Spot_Locali`, 10 file scelti = 8,97 minuti, non
  tutti i 503): 10 epoche, batch 8 su RTX 4060 Ti, validazione di 8 s da `01 - 104 .mp3`
  (non inclusa tra i 10 file). Output: `Modelli/Test-Nicola.pth` +
  `added_IVF672_Flat_nprobe_1_Test-Nicola_v2.index`; 3 checkpoint valutati (e5, finale, e10,
  due conversioni ciascuno), migliore `e5` con score 2,55. La prova del modello finale
  (7,98 s) ha richiesto 3,4 s. Il job era di prova: cache rimossa, modello conservato.
- **Test periodico durante il training**: non attivato di default. Eseguirlo a ogni epoca
  consuma GPU e VRAM condivisa col training e allunga sensibilmente i tempi; la valutazione
  automatica di fine training copre già il confronto tra checkpoint. Per training lunghi si
  può aggiungere in futuro un'opzione esplicita (es. ogni N checkpoint, in CPU/su richiesta).
- **Campione generato da TTS**: tecnicamente possibile e automatizzabile (fissare una frase
  TTS, convertirla a ogni checkpoint), ma richiede un modello TTS scaricato in memoria e
  aggiunge tempo; non è necessario per il confronto, perché un campione audio pulito mai visto
  nel training è più oggettivo. Non è attivato.
