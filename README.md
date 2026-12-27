# LexSecure

LexSecure is a website for private messages between lawyers. It encrypts a message and hides it inside an ordinary photo. The receiver opens it with a secret key, which the sender shares outside the app.

This is a student project. Use invented messages only.

## How it works

```
SENDER                                                      RECEIVER

1. Write the message                                        7. Open the image
        |                                                      with the secret key
2. Encrypt it (AES-256-GCM)                                        ^
        |                                                          |
3. Add error correction (Reed-Solomon)                             |
        |                                                          |
4. Hide it in a photo (our GAN model)                              |
        |                                                          |
5. Check the image (detector and SHAP)                             |
        |                                                          |
6. Send the image  ------------------------------------------------+

The secret key never travels with the image. The sender gives it to the
receiver in another way, for example by phone.
```

- **Error correction** repairs the few bytes that can be read wrongly from the image.
- **The detector** guesses whether an image hides a message. **SHAP** shows which parts of the image led to that guess.
- **A wrong key or a changed image** shows an error and never a part of the message.

### Main parts of the code

| Part | Where | Job |
|---|---|---|
| Website | `frontend/` | React and TypeScript pages for the sender and receiver |
| Backend | `backend/` | FastAPI server, accounts, inbox and PostgreSQL database |
| Key management | `security/key_management.py` | Makes and checks keys |
| Encryption and decryption | `security/encryption.py`, `security/decryption.py` | AES-256-GCM with a new 96-bit nonce for each message; one general error for any failure |
| Payload format | `security/payload.py` | Adds 37 bytes: magic, version, length, nonce and tag |
| Error correction | `security/error_correction.py` | RS(255,207): repairs up to 24 wrong bytes in each 255-byte block |
| GAN connection | `integration/gan_adapter.py` | The only security code that calls the GAN; checks every image before returning it |
| Send and receive | `steganography/` | `send_message(text, key)` and `receive_and_decrypt(png, key)` |
| Pipeline | `integration/pipeline.py` | Entry point for the backend, with safe error codes |
| Our GAN model | `ai_models/gan/` | Hides the data in a photo and reads it back |
| Detector and SHAP | `ai_models/detection/` | Checks the image and explains the result |

More details: [API](docs/api_contracts.md), [website decisions](docs/design/decisions.md) and [GAN interface](docs/GAN_INTERFACE_CONTRACT.md).

### Limits of one message

- At most **6,587 UTF-8 bytes**: about 6,500 English or 3,200 Arabic characters.
- The image is 256x256 pixels and must stay a **PNG**. JPEG and other lossy formats destroy the hidden message.

### Activity log

The database records who logged in, prepared, sent or opened a message, or used a wrong key, and when. It never records the message, key, password or email text.

## Run it on a new laptop

The commands are for Windows PowerShell. We did not test macOS or Linux. There, use `python3.11 -m venv env` and `source env/bin/activate`. On a Mac, you will probably also need to remove `+cpu` from the two torch lines in `backend/requirements.txt`.

### 1. Install the programs

- Git
- [Python 3.11](https://www.python.org/downloads/) (not a newer version)
- [Node.js](https://nodejs.org/) 22 (tested with 22.24)
- [PostgreSQL](https://www.postgresql.org/download/) (tested with 17). Remember the password that you choose for the user `postgres`.

### 2. Get the project and install its packages

```powershell
git clone https://github.com/MayaEissa24/LexSecure.git
cd LexSecure
py -3.11 -m venv env
.\env\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
cd frontend
npm ci
cd ..
```

- If there is no `frontend\package.json`, the website is not in `main` yet. Run `git switch feature/fullstack` first.
- If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process Bypass` and try again.

### 3. Create the database

```powershell
& "C:\Program Files\PostgreSQL\17\bin\createdb.exe" -U postgres lexsecure
```

### 4. Write your settings

```powershell
Copy-Item backend\.env.example backend\.env
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `backend\.env` and change two lines:

- `DATABASE_URL`: replace `YOUR_DB_USER` with `postgres` and `YOUR_DB_PASSWORD` with your PostgreSQL password. Write special characters in their URL form, for example `%40` for `@`.
- `JWT_SECRET`: paste the long text that the second command printed.

Never put `backend\.env` on GitHub or send it to anyone.

### 5. Create the tables

```powershell
python -m alembic -c backend\alembic.ini upgrade head
```

### 6. Add the cover photos

**The cover photos are not on GitHub.** Without them, the app cannot create messages. Choose one way:

**A. Copy them** from a teammate. Put the 26 photos and `approved.json` in `assets\covers\`.

**B. Download them** from COCO, then import them and test them with our GAN model:

```powershell
$ids = 12280, 14380, 25593, 46804, 107087, 130699, 187144, 190007, 196442,
       203488, 208901, 236914, 284623, 292330, 340015, 347335, 359677, 370711,
       393014, 405205, 459809, 491613, 548506, 551815, 568710, 572517
New-Item -ItemType Directory -Force output\coco_photos | Out-Null
foreach ($id in $ids) {
    $name = "{0:D12}.jpg" -f $id
    curl.exe -sS -o "output\coco_photos\$name" "http://images.cocodataset.org/val2017/$name"
}
python -m examples.import_covers output\coco_photos
python -m examples.screen_covers
```

The last line must say `26 of 26 covers approved`. Use way B only when `assets\covers\` is empty, because the import adds photos and never replaces them. A photo is approved when its worst block has 8 wrong bytes or fewer. `assets/covers_demo/` contains only a small demo set, and the app does not use it.

### 7. Start the app

Use two PowerShell windows, both in the project folder.

Backend:

```powershell
.\env\Scripts\Activate.ps1
python -m uvicorn main:app --app-dir backend
```

Website:

```powershell
cd frontend
npm run dev
```

Open <http://localhost:5173>. To try the full path, create two accounts and send a message from one to the other. `http://localhost:8000/health` shows whether the backend can reach the database.

### Try only the security part

This needs the cover photos, but not the database or the website:

```powershell
python -m examples.demo          # you type the key (hidden)
python -m examples.demo --auto   # automatic
```

## Tests

```powershell
python -m pytest -q
cd frontend
npm test
```

The backend tests create and use a separate database, `lexsecure_test`. They never change `lexsecure`.

### Results

| Test | Date | Result |
|---|---|---|
| Backend tests | 27 December 2026 | 301 passed, 3 skipped |
| Website unit tests | 27 December 2026 | 21 passed |
| Complete website in Chrome, 611 checks | 27 December 2026 | All passed |
| Setup steps above in a fresh copy | 28 December 2026 | Worked |
| Backend tests in the fresh copy, before adding the cover photos | 28 December 2026 | 282 passed, 22 skipped |

- **The Chrome checks** cover English and Arabic messages, a wrong key, a damaged image, a third user, an expired login, a server restart, phone sizes, and that the key and message are never in the browser storage, URL or console. Their scripts are not in this repository.
- **The 3 skipped tests** need a GPU (1) or the COCO test images (2). Without the cover photos, 19 more are skipped.
- **Error correction:** 0 failures in our test with 150 images. A failure is possible but rare, and the app then tries another photo.
- **Detector:** 62.7% correct on 150 normal photos and 150 images with hidden data.

### Not tested

- Firefox, Safari and Edge
- A real phone (phone sizes were simulated in Chrome)
- macOS and Linux
- Many users at the same time
- A real server on the internet

## Key handling

- Each message has its own key. The app shows it to the sender and never stores it in the image, the database, files or logs.
- The website keeps the key only in the page's memory. Refreshing the page or logging out removes it.
- The sender must share the key outside the app, and never together with the image.
- The command-line demo also shows a short key fingerprint, which two people can compare by phone. The website does not show it yet.

## Limitations

- **The server sees the message and the key for a moment.** It encrypts and decrypts, so users must trust it. It does not save them.
- **The detector is weak.** It is only about 63% correct, and guessing would give 50%. Its result is a hint, not proof that an image is safe.
- **There are only 26 cover photos, and they are reused.** They are also public. Someone who has the original photo can see that an image was changed. They still cannot read the message without the key.
- **Not every photo works.** The GAN needs ordinary photographs, so photos are tested first and every image is checked before sending.
- **The case number is not encrypted.** Do not write client names in it.
- **The website was tested only in Chrome.**
- **The app is set up for one computer.** It has no HTTPS and is not ready for real clients.

## Future work

- **Public-key encryption:** each user has a public and a private key, so nobody has to share a secret key. If encryption also moves to the browser, the server no longer sees the message.
- **A stronger detector:** train a separate and larger model on more images, so that its result is more useful.
- **More photos:** a larger, private set that is used only once, or the user's own photos, with licences that allow changes.

## Photo source and credits

The 26 cover photos come from the [COCO](https://cocodataset.org/) val2017 dataset, and the originals are from Flickr. They were not used to train our GAN model. The app crops and resizes them to 256x256 and hides data in them, so the images in the app are changed versions.

The licence is the one recorded by COCO. We checked the Flickr pages on 28 December 2026.

| COCO number | Photo | Photographer | Licence |
|---|---|---|---|
| 12280 | [Antwerp Central Station](https://www.flickr.com/photos/casamatita/8544258219/) | Dave Collier | CC BY 2.0 |
| 14380 | [Train station, Barcode](https://www.flickr.com/photos/nunocardoso/8750190611/) | Nuno Cardoso | CC BY-NC-ND 2.0 (1) |
| 25593 | [Tokyo street sign](https://www.flickr.com/photos/57318898@N00/5871816572/) | LucyPB2urJelly | CC BY-NC-ND 2.0 |
| 46804 | [SHEEP-BERNERAY](https://www.flickr.com/photos/dreamisles/7197037998/) | hazelisles | CC BY-NC-ND 2.0 (1) |
| 107087 | [Batsy keeps getting in my car when I'm home for lunch](https://www.flickr.com/photos/mirsasha/278683730/) | mirsasha | CC BY-NC-ND 2.0 |
| 130699 | [Army v. Air Force Academy Ultimate Frisbee](https://www.flickr.com/photos/west_point/8158796553/) | West Point - The U.S. Military Academy | CC BY-NC-ND 2.0 |
| 187144 | [P1000199](https://www.flickr.com/photos/alain_caraco/7858381216/) | Alain Caraco | CC BY-NC-SA 2.0 |
| 190007 | [Fun in the sun](https://www.flickr.com/photos/34094515@N00/6877678857/) | Richard Taylor | CC BY 2.0 (1) |
| 196442 | [Kiting In Finse](https://www.flickr.com/photos/noxstar/3419000752/) | Espen Faugstad | CC BY-NC-SA 2.0 (1) |
| 203488 | Parking meter and tree | Unknown (2) | CC BY-NC-ND 2.0 |
| 208901 | [Airplane Flying Over](https://www.flickr.com/photos/78428166@N00/5773232566/) | Tony Alter | CC BY 2.0 |
| 236914 | [Happy Valentine's Day](https://www.flickr.com/photos/professorbop/4345308703/) | Professor Bop | CC BY-NC-ND 2.0 |
| 284623 | [cat in sink](https://www.flickr.com/photos/consumerist/3697788816/) | Consumerist Dot Com | CC BY 2.0 |
| 292330 | [Gone to the dogs](https://www.flickr.com/photos/paulhadsall/4676915205/) | Paul Hadsall | CC BY-NC 2.0 |
| 340015 | [My HQ](https://www.flickr.com/photos/mikedent/3596020002/) | Mike Dent | CC BY-NC-ND 2.0 |
| 347335 | Breakfast plate | Unknown (2) | CC BY 2.0 |
| 359677 | Kite surfer above the sea | Unknown (2) | CC BY-NC-ND 2.0 |
| 370711 | [Self-portrait with umbrellas, shoes, and stuff](https://www.flickr.com/photos/davemarcus/421530758/) | Dave Marcus | CC BY-NC-SA 2.0 |
| 393014 | [Coppa](https://www.flickr.com/photos/wu_135/4582327984/) | wu_135 | CC BY 2.0 |
| 405205 | [HIALEAH TRANSIT BUS #8843 B](https://www.flickr.com/photos/78787348@N06/7313042294/) | MARCOS | CC BY-NC-SA 2.0 |
| 459809 | [SF Bay](https://www.flickr.com/photos/barnkat/3767481748/) | Kat Barnes | CC BY-NC-SA 2.0 |
| 491613 | [Atlanta:Athens Trip - 50.jpg](https://www.flickr.com/photos/foresmac/1352737536/) | Additive Theory | CC BY-NC-ND 2.0 |
| 548506 | [148/365+1 Fruits](https://www.flickr.com/photos/wikidave/7172313601/) | Dave Crosby | CC BY-SA 2.0 |
| 551815 | [sweet cats](https://www.flickr.com/photos/lissame/2126259110/) | Melissa Trachtenberg | CC BY-NC-SA 2.0 |
| 568710 | [P1000641](https://www.flickr.com/photos/rubberbandage/4042298432/) | Colin Kinlund | CC BY-NC-ND 2.0 |
| 572517 | [Polar bear](https://www.flickr.com/photos/madjo/8754578923/) | Marcel "MadJo" de Jong | CC BY 2.0 |

1. The Flickr page now says "All rights reserved". COCO recorded the older Creative Commons licence.
2. We could not find the photo on Flickr any more, so the title is our own description.

**Licences:** [BY](https://creativecommons.org/licenses/by/2.0/), [BY-SA](https://creativecommons.org/licenses/by-sa/2.0/), [BY-NC](https://creativecommons.org/licenses/by-nc/2.0/), [BY-NC-SA](https://creativecommons.org/licenses/by-nc-sa/2.0/) and [BY-NC-ND](https://creativecommons.org/licenses/by-nc-nd/2.0/). NC means no commercial use. ND means that changed versions may not be shared. The app changes the photos, so the 11 ND photos must be replaced before any public use.
