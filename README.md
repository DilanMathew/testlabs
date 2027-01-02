# Balaji X Rays – Lab Management Software (offline)

Desktop software for a blood-collection / pathology lab. It runs on the lab's own Windows PC, needs no internet, and keeps all data on that PC.

**Features**
- Patient registration and visits, with automatic Patient IDs and Visit/Sample numbers
- Referral tracking: Self / Doctor / Hospital, with doctor and hospital **commissions**, statements, paid/unpaid tracking and Excel export
- The lab's own test list (from its report forms and Agappe CLIA kit inserts), in report sections: Haematology, Biochemistry, Serology, Thyroid, Fertility Hormones, Tumour Markers, Vitamins and Clinical Pathology. Male/female ranges, kit reference tables (age, pregnancy and cycle-phase ranges) printed under the result, and 5 packages. Everything is editable under **Tests**.
- Billing, discounts, part-payments and a receipt PDF
- Result entry with automatic High/Low flags
- **Simple results workflow**: enter results, mark the report ready, print. Results can be **corrected at any time**, and every change is recorded in the activity log.
- PDF report for the lab's **printed letterhead paper**: only the patient details and results are printed, in letters as big as the page allows. **Copy to send** makes the same report with the letterhead drawn (blue/red bands, SB logo, address, faded logo), for WhatsApp or email. Every category (Haematology, Biochemistry, ...) starts on a new page with the patient details at the top. Receipts are printed on plain A4 with the letterhead drawn. The paper for each, and the blank space kept for the printed heading, can be changed in Admin → Lab settings & logo. Same layout as the lab's printed forms: Investigation Done | Result | Unit | Normal, abnormal values in bold, and space for the Laboratory Technologist to sign.
- **Logins** for the doctor/owner (full access) and technicians (no access to money, commissions or settings), with an **activity log** of who did what
- **Automatic daily backup** to this PC and to a USB drive or cloud folder, plus one-click restore
- **Licence key** with expiry and grace period. An expired licence only pauses *new* registrations; old data always stays available.
- Runs like a normal app: desktop icon, its own window, tray icon, starts with Windows

---

## A. Installing at the lab (Windows)

1. Get the installer `BalajiXRays-Setup-x.y.z.exe` (see section D).
2. Double-click it. Windows may show **"Windows protected your PC"**, because the installer is not code-signed: click **More info → Run anyway**.
3. Keep both options ticked: **Desktop icon** and **Start automatically when Windows starts**. Auto-start keeps the daily backup running.
4. Balaji X Rays opens in its own window. Its icon (red drop) sits in the system tray near the clock. Right-click it for **Open / Back up now / Quit**.

The data lives in `C:\ProgramData\BalajiXRays` and is **kept if the software is uninstalled or updated**.

**Updating:** run the newer installer over the old one. The data is untouched.

### First-time setup (inside the app)
1. Create the **doctor / owner** account. This name is printed as "approved by" on reports.
2. **Admin → Lab settings & logo**: lab name, address and pathologist, then upload the **logo** and **signature**. For the signature, sign on white paper, photograph it and crop it tightly.
3. **Admin → Backup & restore**: if you want a second copy, paste the folder path (for example `D:\Backup Data`, a USB drive, or a Google Drive/OneDrive folder) and click **Save**. The first backup is made straight away, so you see at once if the folder works. The folder is optional.
4. **Admin → Users**: add a login for each technician or receptionist.
5. **Hospitals / Doctors**: add referrers and their commission %.
6. **Tests**: check prices, and have the pathologist **verify every reference range** against the lab's analyser and reagent kit inserts.
7. **Admin → Licence**: install the licence file from the developer. A 30-day trial runs until then.

### Other PCs in the lab (optional)
Tick **Admin → Lab settings → Allow other computers…**, then restart the software (tray icon → Quit, then open it again). Other PCs open `http://<main-PC-IP>:5000` in Edge or Chrome. Allow the app through the Windows firewall if asked.

## B. Daily workflow
1. **+ New Visit**: patient, referral (Self / Doctor / Hospital), tests or package, discount, payment → **Receipt PDF**.
2. **Mark sample collected**.
3. **Enter results → Save & mark report ready → Report PDF**.
4. Wrong value? Open **Edit results**, correct it and save. The PDF shows the new value straight away. Tests and billing can also be changed at any time.
5. Doctor: **Commissions** → filter by month → pay → **Mark selected as paid** / **Export CSV**.

| | Doctor / Owner | Technician / Reception |
|---|---|---|
| Register patients, billing, receipts | ✔ | ✔ |
| Enter and correct results, print reports | ✔ | ✔ |
| Delete a visit | ✔ | ✖ |
| Commissions, doctors, hospitals, income figures | ✔ | ✖ |
| Change prices, tests, packages, settings, users, backup, licence | ✔ | ✖ |

## C. Backups and restore
- A backup is made every day while the software is running **and after every completed report** (this can be switched off). It goes to `C:\ProgramData\BalajiXRays\backups` and, if set, to the folder you chose. Every backup holds all the data.
- Kept in each place: the last 30 daily and manual backups, the newest 20 taken after reports, and the last one of each day for 30 days.
- The dashboard shows a red warning if a backup has not worked for 2 days (for example, the USB drive was unplugged).
- **Admin → Backup & restore → Restore**: pick a backup and type `RESTORE`. A safety copy of the current data is saved first.
- A backup folder on the same PC does not help if the PC is stolen or its disk fails. Copy it to a USB drive or Google Drive once a week.
- **Monthly check message**: copy it from the Backup page and send it on WhatsApp as your monthly support update.

---

## D. For the developer

### Build the Windows installer
**Automatically (recommended):** every push to GitHub runs **Actions → Build Windows installer**. Open the run and download **BalajiXRays-Windows-Installer** under *Artifacts*. Pushing a tag such as `v1.1.0` also attaches the installer to a GitHub Release.

**On a Windows PC:** install Python 3.12 and [Inno Setup 6](https://jrsoftware.org/isinfo.php), then double-click `packaging\build_windows.bat`.

### Licences (one-time setup, on YOUR computer)
```bash
pip install -r requirements.txt
python tools/make_licence.py init
```
This creates:
- `~/.balaji/licence_private.pem`, your **secret** signing key. **Back it up** to a USB drive. Never share or commit it; if you lose it, you cannot issue licences for existing installs.
- `balaji/licence_pubkey.pem`. **Commit and push it** so the next installer has licensing switched on. Builds without it have licensing off.

For each lab or renewal, read the **Computer ID** from the lab's *Admin → Licence* page and run:
```bash
python tools/make_licence.py issue --lab "Balaji X Rays" --expires 2027-01-31 --machine ABCD-1234-EF56-7890
```
Send the `.lic` file (or its text) to the lab and install it under *Admin → Licence*. `--grace 30` (the default) is the number of days after expiry before new registrations pause. Leave out `--machine` to allow any PC.

### Run from source (Mac / Linux / development)
```bash
./start_mac_linux.sh          # or: python run.py   (--lan, --port 8080, --no-tray)
```
When run from source, data is stored in `./data/`.

### Project layout
```
run.py / packaging/BalajiXRays.py   start the app (launcher: server + window + tray + backups)
balaji/app.py          screens and business logic
balaji/security.py     logins, roles, CSRF protection, activity log
balaji/backup.py       automatic backup, restore
balaji/licence.py      licence check (Ed25519 signatures)
balaji/pdf_report.py   report and receipt PDFs
balaji/db.py           database schema, upgrades, settings
balaji/catalog.py      default tests, ranges, packages
packaging/               PyInstaller recipe, Inno Setup installer, icon, build script
tools/make_licence.py    developer licence tool
```
