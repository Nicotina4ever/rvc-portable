# Componenti scaricabili

RVC Portable separa il codice dai pesi grandi. Il catalogo è `app/components/catalog.json`:
ogni voce dichiara versione, famiglia, licenza, file, URL, dimensione e SHA-256.

## Pesi per l'addestramento

| Componente | Contenuto | Installazione |
|---|---|---|
| `training-pretrained-v2-48k` | `f0G48k.pth`, `f0D48k.pth`, `G48k.pth`, `D48k.pth` | **incluso**: lo scarica `setup.bat`; incorpora il necessario per addestrare a 48 kHz v2 con o senza F0 |
| `training-pretrained-v2-32k` | stessi file a 32 kHz v2 | su richiesta |
| `training-pretrained-v1-32k`, `-40k`, `-48k` | famiglia `pretrained` v1 | su richiesta |

I file stanno in `data/training/assets/<famiglia>/`, con un marcatore in
`data/training/assets/.components/`. Il download verifica dimensione e SHA-256; un file
corrotto non viene mai spostato nella cartella finale.

`setup.bat` installa il pacchetto predefinito; per un archivio locale:

```bat
set RVC_TRAINING_PACK=K:\percorso\RVC-Portable-training-pretrained-v2-48k.zip
setup.bat
```

Da riga di comando:

```bat
runtime\python.exe -B tools\install_components.py --list
runtime\python.exe -B tools\install_components.py --component training-pretrained-v2-48k
runtime\python.exe -B tools\install_components.py --remove training-pretrained-v2-48k
```

## In RVC Portable

Nella sezione **Addestramento → Prerequisiti** ogni pacchetto mostra stato e dimensione.
I pulsanti **Scarica** e **Rimuovi** usano le API `/api/components`. La rimozione libera lo
spazio dei file elencati nel marcatore e non tocca i modelli in `Modelli/`.

## Licenze

I pesi derivano da RVC1006Nvidia (MIT). Prima di pubblicare un pacchetto verificare la
fonte upstream e mantenere le attribuzioni. Il codice applicativo resta nei sorgenti;
runtime e modelli TTS saranno componenti separati nelle fasi successive.
