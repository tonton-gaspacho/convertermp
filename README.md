# Full Converter

Convertisseur audio/vidéo web **Mobile-First & PWA** (PC et smartphone) compatible **YouTube**, **Instagram (Reels/vidéos)** et **Twitter / X**.

## Fonctionnalités

- **Détection intelligente de lien** : coller un lien `twitter.com`, `x.com` ou un **Reel Instagram** (`/reel/`, `/reels/`) bascule automatiquement le format sur **MP4**.
- **Mode MP3 calibré** :
  - Nom de fichier strictement au format `Titre-Auteur.mp3` (nettoyé des caractères interdits).
  - Encodage audio calibré sur le fichier modèle (`44 100 Hz`, stéréo, LAME VBR `-q:a 5` ≈ `130–136 kbps`, soit ~3 Mo pour un titre de 2 min 47 s).
  - Métadonnées **ID3v2.3** (`TIT2`, `TPE1`, `TALB`) + pochette carrée **500×500** (`APIC`, `Cover (front)`) recadrée automatiquement.
- **Mode MP4 universel** :
  - Menu déroulant **360p / 720p (par défaut) / 1080p** avec **estimation du poids en Mo** pour chaque qualité et désactivation automatique des résolutions indisponibles.
  - Flux compatible tous appareils (**H.264 / AAC** + `faststart`).
- **Interface PWA installable** : design sombre/épuré utilisable à une main, barre de progression temps réel, et URL du backend configurable dans les paramètres de l'interface.

---

## Architecture du projet

```text
.
├── .github/workflows/deploy.yml   # Déploiement automatique GitHub Pages (/frontend)
├── frontend/                      # Site statique PWA (GitHub Pages)
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── config.js                  # URL du backend par défaut
│   ├── manifest.json
│   ├── sw.js
│   └── icons/icon.svg
├── backend/                       # API REST FastAPI + yt-dlp + FFmpeg + Mutagen
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── models.py
│   │   └── services/
│   │       ├── url_parser.py
│   │       ├── metadata.py
│   │       ├── tagger.py
│   │       └── converter.py
│   ├── tests/                     # Suite de tests pytest
│   ├── Dockerfile
│   ├── render.yaml
│   └── requirements.txt
└── README.md
```

---

## 1. Développement & test en local

### Prérequis
- **Python 3.12+**
- **FFmpeg** accessible dans le `PATH` (`ffmpeg -version`)

### Lancer le backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell :
.\.venv\Scripts\Activate.ps1
# macOS / Linux :
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

L'API est disponible sur `http://localhost:8000` (documentation interactive sur `http://localhost:8000/docs`).

### Lancer le frontend en local
Depuis la racine du projet :
```bash
python -m http.server 5500 --directory frontend
```
Ouvrez ensuite `http://localhost:5500`. Sur `localhost`, le frontend pointe automatiquement vers `http://localhost:8000`.

### Exécuter la suite de tests
```bash
cd backend
# Windows PowerShell :
$env:PYTHONPATH = "."; .\.venv\Scripts\python.exe -m pytest -v
# macOS / Linux :
# PYTHONPATH=. pytest -v
```

---

## 2. Déployer le backend (Render / Railway / Docker)

GitHub Pages ne pouvant héberger que des fichiers statiques, le backend doit être déployé sur un hébergeur compatible Docker.

### Option A — Render (recommandé, avec `render.yaml`)
1. Poussez ce dépôt sur GitHub (compte `tonton-gaspacho`).
2. Allez sur [render.com](https://render.com) → **New +** → **Web Service**.
3. Connectez votre dépôt GitHub et sélectionnez :
   - **Root Directory** : `backend`
   - **Runtime** : `Docker`
   - **Health Check Path** : `/api/health`
4. Ajoutez la variable d'environnement :
   - `ALLOWED_ORIGINS` = `https://tonton-gaspacho.github.io`
   - *(Recommandé si YouTube bloque l'IP Render)* `YOUTUBE_COOKIES` = contenu d'un fichier `cookies.txt` exporté depuis une session YouTube (format Netscape).
5. Lancez le déploiement et copiez l'URL générée (ex. `https://full-converter-backend.onrender.com`).

### Option B — Railway
1. Allez sur [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**.
2. Dans **Settings**, définissez **Root Directory** = `/backend` (Railway détecte automatiquement le `Dockerfile`).
3. Dans **Variables**, ajoutez `ALLOWED_ORIGINS=https://tonton-gaspacho.github.io`.
4. Dans **Settings → Networking**, cliquez sur **Generate Domain** et copiez l'URL HTTPS générée.

### Option C — Docker (VPS / Fly.io / local)
```bash
cd backend
docker build -t full-converter-backend .
docker run -d -p 8000:8000 \
  -e ALLOWED_ORIGINS="https://tonton-gaspacho.github.io" \
  --name full-converter-backend \
  full-converter-backend
```

---

## 3. Connecter le frontend et activer GitHub Pages (`tonton-gaspacho`)

1. Ouvrez `frontend/config.js` et remplacez `PRODUCTION_BACKEND_URL` par l'URL HTTPS de votre backend déployé :
   ```js
   PRODUCTION_BACKEND_URL: "https://votre-backend.onrender.com",
   ```
   *(Vous pouvez aussi modifier cette URL à tout moment depuis l'icône ⚙ en haut à droite de l'interface web.)*
2. Poussez votre code sur la branche `main` du dépôt GitHub (`https://github.com/tonton-gaspacho/convertermp`).
3. Sur GitHub, ouvrez **Settings → Pages** :
   - Dans **Build and deployment → Source**, choisissez **GitHub Actions**.
4. Le workflow `.github/workflows/deploy.yml` se déclenche automatiquement à chaque push dans `frontend/` et publie le site sur :
   `https://tonton-gaspacho.github.io/convertermp/`
5. **Installer sur mobile (PWA)** : ouvrez l'URL sur Chrome (Android) ou Safari (iOS) → **Ajouter à l'écran d'accueil**.
