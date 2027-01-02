"""End-to-end test of the whole app.  Run:  python tests/test_app.py"""
import os, re, sys, shutil, io, json, tempfile
from datetime import date, timedelta
TMP = tempfile.mkdtemp(prefix="balaji_test_")
D = os.path.join(TMP, "data")
os.environ["BALAJI_DATA_DIR"] = D
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from balaji.db import init_db, connect
init_db()
from balaji.app import app
from balaji import licence as lic, backup as bk
app.config["TESTING"] = False
PASS = []
def check(cond, msg):
    assert cond, msg
    PASS.append(msg)

def tok(c, url="/login"):
    html = c.get(url).data.decode()
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1)

def post(c, url, data, page=None, **kw):
    data = dict(data); data["csrf_token"] = tok(c, page or url)
    return c.post(url, data=data, **kw)

adm = app.test_client()
# 1. first run setup
r = adm.get("/"); check(r.status_code == 302 and "/setup" in r.headers["Location"], "fresh install redirects to setup")
r = adm.post("/setup", data={"username":"doc"}); check(r.status_code == 400, "POST without CSRF token rejected")
r = post(adm, "/setup", {"lab_name":"Balaji X Rays","full_name":"Dr. Ravi","username":"doc","password":"short","password2":"short"})
check(b"at least 6" in r.data, "short password rejected")
r = post(adm, "/setup", {"lab_name":"Balaji X Rays","full_name":"Dr. Ravi","username":"doc","password":"secret123","password2":"secret123"})
check(r.status_code == 302, "admin created at setup")
check(adm.get("/setup").status_code == 302, "setup disabled after first account")
# 2. users
r = post(adm, "/users/new", {"full_name":"Tech Anu","username":"anu","role":"technician","password":"tech1234","active":"1"})
check(r.status_code == 302, "technician created")
r = post(adm, "/users/new", {"full_name":"Dup","username":"ANU","role":"technician","password":"tech1234","active":"1"})
check(b"already taken" in r.data, "duplicate username (case-insensitive) rejected")
# demoting last admin blocked
r = post(adm, "/users/1/edit", {"full_name":"Dr. Ravi","username":"doc","role":"technician","active":"1"})
check(b"at least one active" in r.data, "cannot demote the last admin")
# 3. referrers + branding
post(adm, "/hospitals/new", {"name":"City Care","commission_pct":"15","active":"1"})
post(adm, "/doctors/new", {"name":"Dr. Meera","commission_pct":"12","active":"1"})
from PIL import Image
for kind, size, col in [("logo",(400,200),(11,94,126)),("signature",(500,150),(20,20,120))]:
    b = io.BytesIO(); Image.new("RGB", size, col).save(b, "PNG"); b.seek(0)
    r = adm.post("/settings/branding", data={"csrf_token":tok(adm,"/settings"),"kind":kind,"image":(b, f"{kind}.png")}, content_type="multipart/form-data")
    check(os.path.exists(f"{D}/branding/{kind}.png"), f"{kind} uploaded")
b = io.BytesIO(b"not an image")
r = adm.post("/settings/branding", data={"csrf_token":tok(adm,"/settings"),"kind":"logo","image":(b,"x.png")}, content_type="multipart/form-data", follow_redirects=True)
check(b"not a readable image" in r.data, "invalid image rejected")

# 4. technician
tech = app.test_client()
r = post(tech, "/login", {"username":"anu","password":"wrong"}); check(b"Wrong username" in r.data, "wrong password rejected")
r = post(tech, "/login", {"username":"anu","password":"tech1234"}); check(r.status_code == 302, "technician logs in")
for url in ["/commissions","/doctors","/hospitals","/settings","/users","/backup","/audit","/settings/licence","/tests/1/edit","/commissions.csv"]:
    r = tech.get(url); check(r.status_code == 302 and r.headers["Location"].endswith("/"), f"technician blocked from {url}")
html = tech.get("/").data.decode(); check("Unpaid commission" not in html and "Commissions" not in html, "technician dashboard hides commissions")
r = post(tech, "/visits/new", {"name":"Priya","age":"34","gender":"Female","referral_type":"Doctor","doctor_id":"1",
      "doctor_commission_pct":"50","test_ids":["1","15"],"paid_amount":"500","payment_mode":"Cash"})
check(r.status_code == 302, "technician registers visit")
c = connect(); v = c.execute("select * from visits where id=1").fetchone()
check(v["doctor_commission_pct"] == 12 and v["created_by"] == "anu", "technician cannot override commission %; created_by recorded")
check(b"Commission" not in tech.get("/visits/1").data.replace(b"commission %",b""), "technician visit page hides commission")
params = c.execute("select p.id, p.ref_low, p.ref_high, p.options from visit_tests vt join parameters p on p.test_id=vt.test_id where vt.visit_id=1").fetchall()
form = {f"p_{p['id']}": (p["options"].split("|")[0] if p["options"] else (str(p["ref_high"]*1.5) if p["ref_high"] else str((p["ref_low"] or 1)*1.1))) for p in params}
form["remarks"] = "check"
r = post(tech, "/visits/1/results", dict(form, action="draft")); check(r.status_code == 302, "technician saves results")
check(connect().execute("select status from visits where id=1").fetchone()[0] == "Sample Collected", "status moves to Sample Collected")
r = post(tech, "/visits/1/results", dict(form, action="complete")); check(r.status_code == 302, "technician can mark report ready")
v = connect().execute("select * from visits where id=1").fetchone()
check(v["status"] == "Completed" and v["reported_at"] and v["approved_by"] == "Tech Anu", "report completed, reported time and user recorded")
pdf1 = tech.get("/visits/1/report.pdf"); check(pdf1.data[:4] == b"%PDF", "report PDF")
open(os.path.join(TMP, "report_before.pdf"),"wb").write(pdf1.data)
# 5. completed reports stay fully editable
k = list(form)[0]; form2 = dict(form); form2[k] = "13.5"
r = post(tech, "/visits/1/results", dict(form2, action="complete"), page="/visits/1/results")
pid = int(k.split("_")[1])
check(connect().execute("select value from results where visit_id=1 and parameter_id=?", (pid,)).fetchone()[0] == "13.5",
      "completed report can be changed directly")
check(b"13.5" in tech.get("/visits/1/results").data and b"Edit results" in tech.get("/visits/1/results").data, "results page stays editable")
check(tech.get("/visits/1/edit").status_code == 200, "tests/billing editable after completion")
r = post(tech, "/visits/1/edit", {"patient_id":"1","referral_type":"Doctor","doctor_id":"1","test_ids":["1","15","2"],"paid_amount":"500"}, page="/visits/1/edit")
check(connect().execute("select count(*) from visit_tests where visit_id=1").fetchone()[0] == 3, "test added to a completed visit")
pdf2 = adm.get("/visits/1/report.pdf"); open(os.path.join(TMP, "report_after.pdf"),"wb").write(pdf2.data)
check(pdf2.data[:4] == b"%PDF" and "_v" not in pdf2.headers["Content-Disposition"] and "DRAFT" not in pdf2.headers["Content-Disposition"], "PDF always shows latest values")
check(adm.get("/visits/1/amend").status_code == 404, "amend workflow removed")
rc = adm.get("/visits/1/receipt.pdf"); check(rc.data[:4]==b"%PDF", "receipt with logo")

# 6b. the lab's printed letterhead paper: only the patient details and results are printed, in big letters
from reportlab import rl_config
rl_config.pageCompression = 0                       # so the text can be read back from the PDF
def pdf_text(url): return adm.get(url).data
def sizes(pdf): return [float(x) for x in re.findall(rb"/F\d+ ([\d.]+) Tf", pdf)]
def text_heights(pdf):                               # every text on the sheets with its height from the bottom, in cm
    out, y, saved, base = [], 0.0, [], 0.0
    for m in re.finditer(rb"^(q|Q)$|\b(q|Q)\b(?= )|1 0 0 1 [-\d.]+ ([-\d.]+) (cm|Tm)|\(((?:\\.|[^\\)])*)\) Tj", pdf, re.M):
        op = m[1] or m[2]
        if op == b"q": saved.append(y)
        elif op == b"Q": y = saved.pop()
        elif m[4] == b"cm": y += float(m[3])
        elif m[4] == b"Tm": base = float(m[3])
        else: out.append((m[5], (y + base) / 28.35))
    return out
HEAD = [b"V.E. ROAD", b"2337586", b"LABORATORY TECHNOLOGIST", b"For BALAJI X RAYS"]
paper = pdf_text("/visits/1/report.pdf"); copy = pdf_text("/visits/1/report.pdf?letterhead=1")
check(b"Priya" in paper and b"LABORATORY REPORT" in paper and not any(h in paper for h in HEAD) and b"/Subtype /Image" not in paper,
      "letterhead paper: details and results only, no heading, logo or signature block")
check(all(h in copy for h in HEAD) and b"/Subtype /Image" in copy, "copy to send has the full letterhead")
check(all(h in pdf_text("/visits/1/receipt.pdf").replace(b"AUTHORISED SIGNATORY", HEAD[2]) for h in HEAD), "receipt still draws its letterhead (plain paper)")
low = [t for t, cm_up in text_heights(paper) if cm_up < 5.2 and b"Page " not in t and b"Speedy Recovery" not in t]
high = [t for t, cm_up in text_heights(paper) if cm_up > 29.7 - 3.5]
check(len(text_heights(paper)) > 60 and not low and not high, "nothing printed over the heading or the signature block")
check([t for t, cm_up in text_heights(copy) if cm_up > 29.7 - 3.5], "(the same check does see the drawn heading)")
r = post(tech, "/visits/new", {"name":"Short","age":"30","gender":"Male","referral_type":"Self","test_ids":["1"],"paid_amount":"0"})
vs = int(r.headers["Location"].rsplit("/", 1)[1])
one = connect().execute("select id from parameters where test_id=1").fetchall()
post(tech, f"/visits/{vs}/results", dict({f"p_{p['id']}": "14" for p in one}, action="complete"))
short = pdf_text(f"/visits/{vs}/report.pdf")
check(13.5 in sizes(short) and short.count(b"/Type /Page\n") == 1, "short report: 13.5 pt letters on one sheet")
base = {k: str(v) for k, v in connect().execute("select key, value from settings").fetchall()}
post(adm, "/settings", dict(base, report_paper="plain"))
check(all(h in pdf_text("/visits/1/report.pdf") for h in HEAD) and b"Copy to send" not in adm.get("/visits/1").data, "plain paper setting: letterhead is drawn")
for top, bottom in [("abc", ""), ("99", "99"), ("-5", "0"), ("3,8", "5,6"), ("nan", "inf")]:
    post(adm, "/settings", dict(base, paper_top_cm=top, paper_bottom_cm=bottom))
    check(pdf_text("/visits/1/report.pdf")[:4] == b"%PDF", f"letterhead space {top!r}/{bottom!r}: report still prints")
post(adm, "/settings", base)
check(b"Copy to send" in adm.get("/visits/1").data and not any(h in pdf_text("/visits/1/report.pdf") for h in HEAD), "letterhead paper setting restored")
# every category starts on a new page, also when the page before it has room left
from balaji.pdf_report import build_report
def pages_of(pdf): return [[t for t, _ in text_heights(m)] for m in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S) if b" Tj" in m]
def test_(name, category, n): return dict(name=name, category=category, note="", rows=[dict(name=f"{name} {i}", value="5", unit="%", low=1, high=9, ref_text="", normal_value="", flag="") for i in range(n)])
c = connect(); V, PT = (dict(c.execute(f"select * from {t} where id=1").fetchone()) for t in ("visits", "patients")); c.close()
def layout(*sections, **kw):
    pg = pages_of(build_report(base, V, PT, "Self", list(sections), **kw))
    return pg, [[t.decode() for t in p if t.isupper() and t.decode() in CATS] for p in pg]
CATS = ["HAEMATOLOGY", "BIOCHEMISTRY", "SEROLOGY", "MY OWN", "SECOND OWN"]
for kw in (dict(preprinted=True), dict()):
    pg, heads = layout(*[test_(f"Blood {k}", "Haematology", 12) for k in range(4)], test_("Sugar", "Biochemistry", 1), test_("Widal", "Serology", 4), **kw)
    check(heads == [["HAEMATOLOGY"], [], ["BIOCHEMISTRY"], ["SEROLOGY"]], f"Haematology takes 2 pages, then Biochemistry and Serology start on their own pages {heads}")
    check(all(any(b"Blood" in t for t in p) for p in pg[:2]) and not any(b"Blood" in t for p in pg[2:] for t in p), "no Haematology result on another category's page")
    check([b"Priya" in p for p in pg] == [True, False, True, True] and all(any(b"Priya  -  " in t and f"Page {i} of 4".encode() in t for t in p) for i, p in enumerate(pg, 1)),
          "patient details at the start of every category, and name with page number on every sheet")
    check([b"*** End of Report ***" in p for p in pg] == [False, False, False, True], "End of Report only on the last page")
pg, heads = layout(test_("A", "My own", 2), test_("B", "Second own", 2), test_("C", "My own", 2), preprinted=True)
check(heads == [["MY OWN"], ["SECOND OWN"]], "tests of a category the lab added itself stay together")
check(len(layout(test_("Hb", "Haematology", 1), preprinted=True)[0]) == 1 and len(layout(preprinted=True)[0]) == 1, "one category or no results: one page, no blank sheet")
rl_config.pageCompression = 1

# 7. backup + restore
import threading
def wait_backup():                                   # the backup after a report runs in the background
    for t in threading.enumerate():
        if t.name == "report-backup": t.join(30)
wait_backup()
check(any(f.endswith("_report.db") for f in os.listdir(f"{D}/backups")), "no folder set: backup after each report is saved on this PC")
with app.app_context():
    from balaji.db import get_settings
    h = bk.status(get_settings()); check(h["ok"], "the extra folder is optional: no warning without it")
ext = os.path.join(TMP, "usb", "Backup Data"); os.makedirs(os.path.join(TMP, "usb"))
n_pc = len(os.listdir(f"{D}/backups"))
r = post(adm, "/backup", {"backup_dir": f' "{ext}" ', "backup_keep":"5"}, follow_redirects=True)
check(connect().execute("select value from settings where key='backup_dir'").fetchone()[0] == ext, "path pasted with quotes is accepted")
check(r.data.count(b"backup saved") == 2 and len(os.listdir(ext)) == 1 and len(os.listdir(f"{D}/backups")) == n_pc + 1, "saving the folder makes the first backup there at once")
r = post(adm, "/backup/now", {}, page="/backup", follow_redirects=True)
check(len(os.listdir(ext)) == 2 and len(os.listdir(f"{D}/backups")) == n_pc + 2, "backup written to PC and external folder")
for wrong in ("Backup Data", os.path.join(D, "backups")):
    r = post(adm, "/backup", {"backup_dir": wrong, "backup_keep":"5"}, follow_redirects=True)
    check((b"full folder path" in r.data or b"own folder" in r.data) and connect().execute("select value from settings where key='backup_dir'").fetchone()[0] == ext, f"unusable backup folder refused: {os.path.basename(wrong)}")
from balaji.db import get_settings
with app.app_context():
    check(bk.status(get_settings())["ok"], "backup health OK")
post(adm, "/backup", {"backup_dir": os.path.join(TMP, "no_such_drive", "Backup"), "backup_keep":"5"})
res = bk.run_backup("test"); check(any(e and "not found" in e for _,_,e in res), "missing USB drive reported")
post(adm, "/backup", {"backup_dir": ext, "backup_keep":"5"})
for i in range(7): bk.run_backup("test")
check(len(os.listdir(ext)) <= 5, "old backups pruned to keep count")
# a completed report is backed up by itself, and the backup holds that report
import sqlite3
def reports(folder): return sorted(f for f in os.listdir(folder) if f.endswith("_report.db"))
check(reports(ext) == [], "no report backup in the folder yet")
post(tech, "/visits/1/results", dict(form2, remarks="LAST PATIENT", action="draft")); wait_backup()
check(reports(ext) == [], "saving unfinished results makes no backup")
post(tech, "/visits/1/results", dict(form2, remarks="LAST PATIENT", action="complete")); wait_backup()
got = reports(ext); check(len(got) == 1, "completing a report makes a backup in the chosen folder")
x = sqlite3.connect(os.path.join(ext, got[0]))
check(x.execute("select status, remarks from visits where id=1").fetchone() == ("Completed", "LAST PATIENT"), "that backup holds the report just completed")
x.close()
check(not [f for f in os.listdir(ext) if ".part" in f], "no half-written files left")
post(adm, "/backup", {"backup_dir": ext, "backup_keep":"5", "after_report_present":"1"})
post(tech, "/visits/1/results", dict(form2, action="complete")); wait_backup()
check(len(reports(ext)) == 1, "backup after each report can be switched off")
post(adm, "/backup", {"backup_dir": ext, "backup_keep":"5", "after_report_present":"1", "backup_after_report":"1"})
# many reports a day never push out the older days
for day in range(1, 11):
    for n in range(25): open(os.path.join(ext, f"balaji_backup_202611{day:02d}_{n:06d}_report.db"), "w").close()
open(os.path.join(ext, "balaji_backup_20261101_000000.db.part"), "w").close()
open(os.path.join(ext, "holiday photo.jpg"), "w").close()
daily = [f for f in os.listdir(ext) if f.endswith(".db") and not f.endswith("_report.db")]
bk.run_backup("report"); left = reports(ext)
days = [f[14:22] for f in left]
check(len(left) == 23 and days.count("20261110") == 18 and [f"202611{d:02d}" in days for d in range(1, 11)] == [False]*6 + [True]*4,
      f"newest 20 report backups kept, and the last one of each of 5 days ({len(left)})")
check("balaji_backup_20261109_000024_report.db" in left, "the one kept for a day is its last")
check(all(f in os.listdir(ext) for f in daily), "report backups never push out the daily ones")
check("holiday photo.jpg" in os.listdir(ext) and not [f for f in os.listdir(ext) if ".part" in f], "other files in the folder are never touched")
for f in left:
    if f.startswith("balaji_backup_202611"): os.remove(os.path.join(ext, f))
# closed before the backup finished: done at the next start
c = connect(); c.execute("update settings set value='2026-01-01 00:00:00' where key='backup_local_last'"); check(bk._due(c) == "auto", "daily backup due")
c.execute("update settings set value=? where key='backup_local_last'", (str(date.today()) + " 00:00:00",))
late = bk._due(c); c.execute("update visits set reported_at=null"); check(late in ("report", "auto") and bk._due(c) in (None, "auto"), "missed report backup is made at the next start")
c.rollback(); c.close()
post(tech, "/visits/new", {"name":"After Backup","referral_type":"Self","test_ids":["2"]})
n_before = connect().execute("select count(*) from visits").fetchone()[0]
name = sorted(os.listdir(ext))[-1]
# a backup taken BEFORE the "After Backup" visit: use the earliest in local
lst = [b for b in bk.list_backups(connect()) if b["where"]=="This PC" and not b["name"].endswith("_report.db")]
target = lst[-1]  # oldest
r = post(adm, "/backup/restore", {"name": target["name"], "where": "This PC", "confirm":"nope"}, page="/backup", follow_redirects=True)
check(b"Type RESTORE" in r.data, "restore needs confirmation")
r = post(adm, "/backup/restore", {"name": target["name"], "where": "This PC", "confirm":"RESTORE"}, page="/backup")
n_after = connect().execute("select count(*) from visits").fetchone()[0]
check(n_before == 3 and n_after == 2 and not connect().execute("select 1 from patients where name='After Backup'").fetchone(), f"restore brought back old data ({n_before}->{n_after})")
check(adm.get("/").status_code == 302, "logged out after restore")
post(adm, "/login", {"username":"doc","password":"secret123"})
check(adm.get("/").status_code == 200, "admin logs in again after restore")
r = adm.get("/backup/download?name=../../etc/passwd&where=This PC"); check(r.status_code == 404, "backup download path traversal blocked")

# 8. licence
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
key = Ed25519PrivateKey.generate()
pub = os.path.join(TMP, "pub.pem")
open(pub,"wb").write(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
lic.PUBKEY_PATH = pub
c = connect()
def setinst(days):
    c.execute("update settings set value=? where key='installed_on'", ((date.today()-timedelta(days=days)).isoformat(),)); c.commit()
setinst(5); check(lic.status({"installed_on":(date.today()-timedelta(days=5)).isoformat()})["state"]=="trial", "trial state")
setinst(40)
r = adm.get("/visits/new"); check(b"New visits are paused" in r.data, "expired trial blocks new visits")
check(adm.get("/visits/1/report.pdf").data[:4]==b"%PDF" and adm.get("/patients/1").status_code==200, "old reports & patients still open when blocked")
def install(exp, machine="*", grace=30, k=key):
    t = lic.sign(k, "Balaji X Rays", exp, machine, grace)
    return post(adm, "/settings/licence", {"licence_text": t}, follow_redirects=True)
r = install((date.today()+timedelta(days=200)).isoformat(), machine="AAAA-BBBB-CCCC-DDDD")
check(lic.status()["state"]=="wrong_machine", "licence for another PC rejected")
r = install((date.today()+timedelta(days=200)).isoformat(), machine=lic.machine_id())
check(lic.status()["state"]=="valid" and adm.get("/visits/new").status_code==200, "valid licence allows new visits")
install((date.today()-timedelta(days=10)).isoformat())
check(lic.status()["state"]=="grace" and b"New visits are paused" not in adm.get("/visits/new").data, "grace period still allows visits")
install((date.today()-timedelta(days=45)).isoformat())
check(lic.status()["state"]=="expired" and b"New visits are paused" in adm.get("/visits/new").data, "expired past grace blocks new visits")
r = post(adm, "/settings/licence", {"licence_text": lic.sign(Ed25519PrivateKey.generate(), "Fake", "2099-01-01")}, follow_redirects=True)
check(b"signature is not valid" in r.data and lic.status()["state"]=="expired", "forged licence rejected")
install((date.today()+timedelta(days=365)).isoformat())

# 9. lockout
bad = app.test_client()
for i in range(5): post(bad, "/login", {"username":"anu","password":"x"})
r = post(bad, "/login", {"username":"anu","password":"tech1234"}); check(b"Too many wrong attempts" in r.data, "account locked after 5 wrong passwords")
# 10. audit + all admin pages
html = adm.get("/audit").data.decode()
check("report completed" in html and "report edited" in html and "backup restored" in html and "licence installed" in html, "audit log records key actions")
for url in ["/","/visits","/patients","/patients/1","/visits/1","/visits/1/results","/visits/new","/doctors","/hospitals","/commissions","/tests","/tests/1/edit","/packages","/packages/1/edit","/settings","/users","/users/2/edit","/backup","/settings/licence","/audit","/account","/branding/logo.png"]:
    r = adm.get(url); check(r.status_code == 200, f"admin GET {url}")
# admin can delete a completed visit (after the restore above, visit 1 still exists)
check(post(adm, "/visits/1/delete", {}, page="/visits/1").status_code == 302 and connect().execute("select count(*) from visits where id=1").fetchone()[0]==0, "admin can delete a completed visit")
# logout
# 10b. previous visit dates are refused; today and later are fine
from datetime import datetime as _dt
yday = (date.today() - timedelta(days=1)).isoformat() + "T10:00"
r = post(adm, "/visits/new", {"name":"Past Date","referral_type":"Self","test_ids":["2"],"visit_date": yday})
check(b"cannot be a previous date" in r.data, "previous visit date refused")
r = post(adm, "/visits/new", {"name":"Today Date","referral_type":"Self","test_ids":["2"],
                              "visit_date": date.today().isoformat() + "T23:59"})
check(r.status_code == 302, "today's visit date accepted")

# 11. lab catalog: sections, deleted tests, child ranges, number formatting
from balaji.ranges import limits_for, range_text, is_child
cat = {r["code"]: r for r in connect().execute("select * from tests")}
check(all(c in cat for c in ["CBC","LIPID","LFT","WIDAL","TFT","FSH","LH","AMH","BHCG","PSA","CA125","VITD","VITB12","URINE","STOOL"]),
      "catalog has the lab's tests")
check(not any(c in cat for c in ["IRON","LIPASE","DDIMER","TROPI","CKMB"]), "old tests removed")
check({r[0] for r in connect().execute("select distinct category from tests")} <=
      {"Haematology","Biochemistry","Serology","Thyroid","Fertility Hormones","Tumour Markers","Vitamins","Clinical Pathology"},
      "every test belongs to a report section")
tsh = connect().execute("select p.* from parameters p join tests t on t.id=p.test_id where t.code='TSH'").fetchone()
check(limits_for(tsh, "Male", 8) == (None, None) and limits_for(tsh, "Male", 40) == (0.3, 4.3), "adult-only ranges not applied to children")
check(cat["LIPID"]["report_note"].startswith("Lipid risk levels"), "lipid risk table stored")
check(cat["DENGUE"]["price"] == 1300 and "ELISA" in cat["DENGUE"]["name"] and cat["BPIC"]["price"] == 600
      and cat["CBC"]["price"] == 500 and cat["GGT"]["price"] == 300, "lab's prices loaded (Dengue ELISA 1300, BPIC 600)")
lft_params = [r[0] for r in connect().execute(
    "select p.name from parameters p join tests t on t.id=p.test_id where t.code='LFT' order by p.sort_order")]
check(lft_params[-1] == "Gamma GT (GGT)" and len(lft_params) == 10, "GGT included in LFT")
from balaji.ranges import range_text as _rt
wbc = connect().execute("select ref_low, ref_high from parameters where name='Total W.B.C. Count' limit 1").fetchone()
plt = connect().execute("select ref_low, ref_high from parameters where name='Platelet Count' limit 1").fetchone()
check(_rt(*wbc) == "Upto 10,000" and _rt(*plt) == "1,25,000 - 5,00,000", "WBC and platelet ranges as given by the lab")
check(connect().execute("select count(*) from parameters where name like 'E.S.R.%' and ref_high is not null").fetchone()[0] == 0
      and cat["MANTOUX"]["report_note"] == "", "no range for ESR and Mantoux")
check(range_text(0.2, 1.0) == "0.2 - 1.0" and range_text(150000, 450000) == "1,50,000 - 4,50,000" and range_text(None, 37) == "Upto 37",
      "ranges printed like the lab's forms")
post(adm, "/logout", {}, page="/"); check(adm.get("/visits").status_code == 302, "logout works")
print(f"ALL {len(PASS)} CHECKS PASSED")
shutil.rmtree(TMP, ignore_errors=True)
