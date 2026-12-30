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

# 7. backup + restore
ext = os.path.join(TMP, "usb", "BalajiBackup"); os.makedirs(os.path.join(TMP, "usb"))
post(adm, "/backup", {"backup_dir": ext, "backup_keep":"5"})
r = post(adm, "/backup/now", {}, page="/backup", follow_redirects=True)
check(len(os.listdir(ext)) == 1 and len(os.listdir(f"{D}/backups")) == 1, "backup written to PC and external folder")
from balaji.db import get_settings
with app.app_context():
    check(bk.status(get_settings())["ok"], "backup health OK")
post(adm, "/backup", {"backup_dir": os.path.join(TMP, "no_such_drive", "Backup"), "backup_keep":"5"})
res = bk.run_backup("test"); check(any(e and "not found" in e for _,_,e in res), "missing USB drive reported")
post(adm, "/backup", {"backup_dir": ext, "backup_keep":"5"})
for i in range(7): bk.run_backup("test")
check(len(os.listdir(ext)) <= 5, "old backups pruned to keep count")
post(tech, "/visits/new", {"name":"After Backup","referral_type":"Self","test_ids":["2"]})
n_before = connect().execute("select count(*) from visits").fetchone()[0]
name = sorted(os.listdir(ext))[-1]
# a backup taken BEFORE the "After Backup" visit: use the earliest in local
lst = [b for b in bk.list_backups(connect()) if b["where"]=="This PC"]
target = lst[-1]  # oldest
r = post(adm, "/backup/restore", {"name": target["name"], "where": "This PC", "confirm":"nope"}, page="/backup", follow_redirects=True)
check(b"Type RESTORE" in r.data, "restore needs confirmation")
r = post(adm, "/backup/restore", {"name": target["name"], "where": "This PC", "confirm":"RESTORE"}, page="/backup")
n_after = connect().execute("select count(*) from visits").fetchone()[0]
check(n_before == 2 and n_after == 1, f"restore brought back old data ({n_before}->{n_after})")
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
