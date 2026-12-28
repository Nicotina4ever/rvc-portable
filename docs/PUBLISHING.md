# Pubblicare il progetto su GitHub

Questa guida è per chi mantiene il repository. Gli utenti finali trovano invece le
istruzioni in [INSTALL.md](INSTALL.md).

Obiettivo: repository e archivi **leggeri** (sorgenti, UI, docs). Runtime, pesi e modelli non
vengono distribuiti: `runtime\prepare_runtime.bat` / `setup.bat` scaricano solo Python portatile
e i requirements adatti all'hardware del PC.

Dalla 3.5.0 il runtime è **unificato su Python 3.12** (RVC 3.12 senza fairseq + TTS + training).
`setup.bat` lo crea direttamente nella cartella del progetto (Python portatile
python-build-standalone + `requirements/base|runtime|extras.txt`). Un asset runtime
preconfezionato **non viene pubblicato di default**: resta un'opzione per uso offline.

## 0. Prima di pubblicare

- **Licenza**: aggiungi un file `LICENSE` (es. MIT) se vuoi che il progetto sia riutilizzabile.
  Senza licenza restano validi tutti i diritti riservati. Aggiorna la sezione *Licenza* del README.
- **Segreti**: nel repository non devono esserci token Dropbox né percorsi personali.
  Il controllo automatico è:

  ```bash
  python tools/check_repo.py        # (con il runtime)  oppure: python tools/dev.py check-repo
  ```

  Verifica file obbligatori, cartelle locali (`runtime/`, `Modelli/`, `data/`, `da_eliminare/`,
  `dist/`, `.dev/`), file troppo grandi e pattern di segreti.
- **Dimensione**: il repository deve restare nell'ordine di pochi MB. Il `.gitignore` esclude
  già runtime, modelli, dati, quarantena e archiviazioni.

## 1. Creare il repository e fare il primo push

Crea su GitHub un repository **vuoto** (senza README, licenza o .gitignore), poi:

```bash
cd /percorso/rvc-portable
git branch -M main
git remote add origin https://github.com/Nicotina4ever/rvc-portable.git
git add -A
git commit -m "RVC Portable 3.0.0 — backend locale, UI web, multi-OS"
git push -u origin main
```

Controlla che GitHub non segnali file troppo grandi: se succede, manca una voce nel
`.gitignore` (esegui `tools/check_repo.py` e correggi).

## 2. Costruire l'asset del runtime Windows (opzionale)

Normalmente non serve. Su una macchina Windows con il runtime funzionante (quella di sviluppo),
per un archivio offline opzionale:

```bat
runtime\python.exe -B tools\build_runtime_asset.py --repo Nicotina4ever/rvc-portable --update-install-conf
```

Il comando:

1. verifica che il runtime importi torch/transformers/fastapi/soundfile;
2. crea `dist\RVC-Portable-runtime-windows-py312-cu118.zip` (~2,5 GB compressi);
3. se supera 2 GiB lo divide in parti `.001`, `.002`, ... (limite GitHub per asset)
   e scrive `dist\*.zip.manifest.json` con l'elenco esatto dei file da caricare;
4. aggiorna `install.conf` con URL, SHA-256, dimensione e numero di parti.

Se l'asset è **già stato costruito** e devi solo aggiornare l'URL (es. dopo aver creato il
repository), usa:

```bat
runtime\python.exe -B tools\build_runtime_asset.py --repo Nicotina4ever/rvc-portable --only-update-conf
```

## 3. Creare una Release con il runtime (opzionale)

Su GitHub → *Releases* → *Draft a new release*:

- **Tag**: `runtime-v3.2.0` (deve corrispondere a quello usato dal comando sopra);
- **Titolo**: `Runtime Windows 3.2.0 (Python 3.12 + CUDA 11.8)`;
- allega **tutti** i file elencati in `dist\*.zip.manifest.json` (lo `.zip` oppure le parti
  `.001`, `.002`, ... con lo stesso nome base dell'URL in `install.conf`);
- pubblica la release.

Verifica che l'URL in `install.conf` risponda (deve iniziare il download):

```text
https://github.com/Nicotina4ever/rvc-portable/releases/download/runtime-v3.2.0/RVC-Portable-runtime-windows-py312-cu118.zip
```

## 4. Committare la configurazione installer

```bash
git add install.conf
git commit -m "Installer: runtime Windows 3.0.0"
git push
```

> `dist/` è ignorato da git: committa solo `install.conf`. Se vuoi conservare l'elenco
> degli asset come documentazione, copia `dist/*.manifest.json` in `docs/` e committalo.

## 5. Test da zero (importante)

Su una cartella pulita, come farebbe un utente:

```bat
git clone https://github.com/Nicotina4ever/rvc-portable.git "D:\Test-RVC"
cd /d "D:\Test-RVC"
setup.bat
run.bat
```

Verifica: download Python (~40 MB) → installazione requirements → `--doctor` con esito `OK`
→ app aperta. Se provi un asset runtime opzionale, verifica anche hash SHA-256 ed estrazione.
Su macOS/Linux: `./scripts/linux/setup.sh` e `./scripts/linux/run.sh`.

## 6. CI e release automatiche

- `.github/workflows/ci.yml`: lint, test unitari/integrazione, cataloghi i18n e igiene repository
  su Windows/macOS/Linux a ogni push.
- `.github/workflows/release.yml` (manuale): crea gli archivi **sorgente** per i tre OS.
  Il runtime Windows non viene ricostruito né allegato in CI: viene creato sul PC dell'utente.
- `.github/workflows/macos-bundle.yml`: costruisce il pacchetto pronto `RVC Portable.app`
  per macOS **arm64** (runner `macos-15`) con Python 3.12, requirements unificati e asset
  RVC 3.12, e produce `RVC-Portable-macOS-arm64.zip` come artefatto.
  Quando si pubblica una release, lo zip viene allegato da solo; in alternativa:
  `gh workflow run macos-bundle.yml` e poi scarica l'artefatto dalla run.

Aggiornando il runtime in futuro, cambia `--tag` (es. `runtime-v3.2.1`) e rilancia il comando:
`install.conf` verrà aggiornato con il nuovo hash.

La release **`v3.5.0`** ospita anche `RVC-Portable-training-pretrained-v2-48k.zip` (pesi
training v2 48 kHz, scaricati su richiesta) e `RVC-Portable-macOS-arm64.zip`. I componenti
opzionali del catalogo (es. runtime llama) devono essere ospitati in una release e referenziati
in `app/components/catalog.json`; i vecchi asset di supporto non vengono conservati.

Il lock del runtime unificato Windows è `requirements/locks/windows-py312-runtime.txt`
(rigenerabile con `runtime\python.exe -m pip freeze`). Se `RUNTIME_WINDOWS_URL` in
`install.conf` è vuoto (default), `setup.bat` costruisce il runtime nella cartella; se contiene
l'URL di una release opzionale, scarica e verifica l'asset.

## 7. Note utili

- GitHub limita ogni asset a **2 GiB**: da qui la divisione in parti; `setup.bat` le ricompone.
- Non serve Git LFS: runtime e modelli non sono versionati. Gli archivi sorgente non includono
  pesi training né modelli; `make_release.py` esclude `models/`.
- Se pubblichi anche i modelli vocali, fallo in una release separata e ricorda che i `.pth`
  possono avere licenze proprie: non caricarli senza permesso.
- Per una release "sorgente" pronta da caricare: `python tools/make_release.py --target windows --target macos --target linux`
  (crea `dist/RVC-Portable-3.0.0-*.zip|tar.gz` + `SHA256SUMS`).
