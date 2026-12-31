"""
Deep checks of every route, permission, edge case and data path.
Run:  python tests/test_deep.py
"""
import io, os, re, shutil, sys, tempfile, sqlite3
from datetime import date, timedelta

TMP = tempfile.mkdtemp(prefix="balaji_deep_")
os.environ["BALAJI_DATA_DIR"] = os.path.join(TMP, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from balaji.db import init_db, connect
init_db()
from balaji.app import app
from balaji import licence as lic, backup as bk
from balaji.security import ADMIN_ENDPOINTS, PUBLIC_ENDPOINTS

OK, FAIL = [], []
def check(cond, msg):
    (OK if cond else FAIL).append(msg)
    if not cond:
        print("FAIL:", msg)

def tok(c, url):
    m = re.search(r'name="csrf_token" value="([^"]+)"', c.get(url).data.decode())
    return m.group(1) if m else ""

def post(c, url, data=None, page=None, **kw):
    data = dict(data or {}); data["csrf_token"] = tok(c, page or url)
    return c.post(url, data=data, **kw)

db = lambda: connect()
q1 = lambda sql, *a: db().execute(sql, a).fetchone()

# ------------------------------------------------------------------ set-up: owner, technician, data
own, tech, anon = app.test_client(), app.test_client(), app.test_client()
post(own, "/setup", {"full_name": "Dr. Owner", "username": "owner", "password": "owner123", "password2": "owner123"})
post(own, "/users/new", {"full_name": "Tech", "username": "tech", "role": "technician", "password": "tech123", "active": "1"})
post(own, "/hospitals/new", {"name": "City Care", "commission_pct": "15", "active": "1"})
post(own, "/doctors/new", {"name": "Dr. Ref", "commission_pct": "10", "active": "1"})
post(tech, "/login", {"username": "tech", "password": "tech123"})
T = {r["code"]: r["id"] for r in db().execute("select id, code from tests")}
price = lambda code: q1("select price from tests where code=?", code)[0]

def visit(c, **f):
    base = {"referral_type": "Self", "paid_amount": "0"}
    base.update(f)
    r = post(c, "/visits/new", base)
    m = re.search(r"/visits/(\d+)$", r.headers.get("Location", ""))
    return (int(m.group(1)) if m else None), r

vid, _ = visit(own, name="Matrix Patient", gender="Female", age="30", test_ids=[str(T["CBC"])])
pid = q1("select patient_id from visits where id=?", vid)[0]
ids = {"vid": vid, "pid": pid, "did": 1, "hid": 1, "tid": T["CBC"], "pkid": 1, "uid": 2}

# ================================================================== A. route x role matrix
print("A. route matrix")
def url_for_rule(rule):
    return (rule.replace("<int:vid>", str(ids["vid"])).replace("<int:pid>", str(ids["pid"]))
            .replace("<int:did>", "1").replace("<int:hid>", "1").replace("<int:tid>", str(ids["tid"]))
            .replace("<int:pkid>", "1").replace("<int:uid>", "2").replace("<kind>", "logo")
            .replace("<path:filename>", "style.css"))
for r in app.url_map.iter_rules():
    if "GET" not in r.methods:
        continue
    url = url_for_rule(r.rule)
    ep = r.endpoint
    ra = anon.get(url)
    if ep in PUBLIC_ENDPOINTS or ep in ("branding_image",):
        check(ra.status_code in (200, 302, 404), f"anon GET {url} -> {ra.status_code}")
    else:
        check(ra.status_code == 302 and "/login" in ra.headers["Location"], f"anon GET {url} redirected to login")
    rt = tech.get(url)
    if ep in ADMIN_ENDPOINTS:
        check(rt.status_code == 302 and rt.headers["Location"].endswith("/"), f"technician blocked from {url}")
    elif ep not in ("setup", "login", "branding_image"):
        check(rt.status_code == 200, f"technician GET {url} -> {rt.status_code}")
    ro = own.get(url)
    if ep == "backup_download":
        check(ro.status_code == 404, "backup download without a file name -> not found")
    elif ep not in ("setup", "login", "branding_image"):
        check(ro.status_code == 200, f"owner GET {url} -> {ro.status_code}")
for r in app.url_map.iter_rules():
    if "POST" in r.methods:
        url = url_for_rule(r.rule)
        check(anon.post(url, data={}).status_code in (400, 302), f"anon POST {url} refused")
        check(own.post(url, data={}).status_code == 400, f"POST {url} without security token refused")
check(own.get("/visits/999999").status_code == 404 and own.get("/patients/999999").status_code == 404, "unknown ids give 404")

# ================================================================== B. unusual input
print("B. unusual input")
weird = "O'Brien & <b>Sons</b> \"Test\""
v_w, r = visit(own, name=weird, age="40", gender="Male", phone="<script>alert(1)</script>",
               clinical_notes="Notes with <tags> & ampersands", test_ids=[str(T["FBS"])])
check(v_w is not None, "patient with quotes / <> / & registered")
page = own.get(f"/visits/{v_w}").data.decode()
check("<b>Sons</b>" not in page and "&lt;b&gt;Sons&lt;/b&gt;" in page and "<script>alert(1)</script>" not in page,
      "special characters shown safely (no HTML injection)")
pdf = own.get(f"/visits/{v_w}/report.pdf"); check(pdf.data[:4] == b"%PDF", "PDF with special characters")
check(own.get(f"/visits/{v_w}/receipt.pdf").data[:4] == b"%PDF", "receipt with special characters")
v_t, _ = visit(own, name="லட்சுமி ப்ரியா Lakshmi", age="30", gender="Female", test_ids=[str(T["HB"])])
check(v_t is not None and own.get(f"/visits/{v_t}/report.pdf").data[:4] == b"%PDF", "Tamil name: no crash")
long_name = "A" * 250
v_l, _ = visit(own, name=long_name, test_ids=[str(T["CBC"]), str(T["LFT"]), str(T["TFT"])])
post(own, f"/visits/{v_l}/results", {"remarks": "Long remark. " * 400, "action": "complete"})
check(own.get(f"/visits/{v_l}/report.pdf").data[:4] == b"%PDF", "very long name and 5,000-character remarks: PDF ok")
v_e, _ = visit(own, name="No Results Yet", test_ids=[str(T["CBC"])])
check(own.get(f"/visits/{v_e}/report.pdf").data[:4] == b"%PDF", "report with no results entered: PDF ok")
v_n, _ = visit(own, name="No Age No Gender", test_ids=[str(T["TSH"])])
pp = {r[0]: r[1] for r in db().execute("select p.name, p.id from parameters p join visit_tests vt on vt.test_id=p.test_id where vt.visit_id=?", (v_n,))}
post(own, f"/visits/{v_n}/results", {f"p_{pp['TSH']}": "6.8", "action": "complete"})
check(q1("select flag from results where visit_id=?", v_n)[0] == "H", "no age / gender: adult range used")
r = post(own, "/patients/new", {"name": "   "}); check(b"name is required" in r.data, "blank patient name refused")
r = post(own, "/visits/new", {"name": "Bad Age", "age": "abc", "referral_type": "Self", "test_ids": [str(T["HB"])]})
check(r.status_code == 302, "non-numeric age does not crash (stored empty)")
check(own.get("/patients?q=%25").status_code == 200 and own.get("/visits?q=%27%22").status_code == 200, "search with % ' \" ok")

# ================================================================== C. billing edge cases
print("C. billing")
v, _ = visit(own, name="Big Discount", test_ids=[str(T["HB"])], discount="99999", paid_amount="0")
row = q1("select gross_amount, discount, net_amount from visits where id=?", v)
check(row[1] == row[0] and row[2] == 0, "discount larger than bill is capped at the bill")
v, r = visit(own, name="Over Pay", test_ids=[str(T["HB"])], paid_amount="99999")
check(v is None and b"cannot be more than the net amount" in r.data, "paying more than the bill is refused")
v, _ = visit(own, name="Neg Pay", test_ids=[str(T["HB"])], paid_amount="-50")
check(q1("select paid_amount from visits where id=?", v)[0] == 0, "negative payment stored as 0")
v, _ = visit(own, name="Collect", test_ids=[str(T["CBC"])], paid_amount="100")
r = post(own, f"/visits/{v}/payment", {"amount": "99999", "payment_mode": "Cash"}, page=f"/visits/{v}", follow_redirects=True)
check(q1("select paid_amount from visits where id=?", v)[0] == 100 and b"not more than the balance" in r.data, "collecting more than the balance refused")
post(own, f"/visits/{v}/payment", {"amount": "400", "payment_mode": "UPI"}, page=f"/visits/{v}")
check(q1("select paid_amount, payment_mode from visits where id=?", v) == (500.0, "UPI") or
      tuple(q1("select paid_amount, payment_mode from visits where id=?", v)) == (500.0, "UPI"), "balance collected, mode saved")
pk = q1("select id from packages where code='PKG-FEVER'")[0]
v, _ = visit(own, name="Package Only", package_ids=[str(pk)], paid_amount="0")
check(q1("select gross_amount from visits where id=?", v)[0] == q1("select price from packages where id=?", pk)[0], "package-only visit billed at package price")
check(q1("select count(*) from visit_tests where visit_id=? and price=0", v)[0] == 6, "package tests listed at 0")
check(own.get(f"/visits/{v}/receipt.pdf").data[:4] == b"%PDF", "package receipt")
v, _ = visit(own, name="Hosp Only", referral_type="Hospital", hospital_id="1", test_ids=[str(T["LFT"])])
row = tuple(q1("select doctor_commission, hospital_commission from visits where id=?", v))
check(row == (0.0, price("LFT") * 0.15), f"hospital referral without doctor: only hospital commission {row}")
v, _ = visit(own, name="Ref Change", referral_type="Doctor", doctor_id="1", test_ids=[str(T["CBC"])])
check(q1("select doctor_commission from visits where id=?", v)[0] == price("CBC") * 0.10, "doctor commission 10%")
post(own, f"/visits/{v}/edit", {"patient_id": str(q1("select patient_id from visits where id=?", v)[0]),
     "referral_type": "Self", "test_ids": [str(T["CBC"])], "paid_amount": "0"})
check(tuple(q1("select referral_type, doctor_id, doctor_commission from visits where id=?", v)) == ("Self", None, 0.0),
      "changing referral to Self removes the commission")
post(tech, f"/visits/{v}/edit", {"patient_id": str(q1("select patient_id from visits where id=?", v)[0]),
     "referral_type": "Doctor", "doctor_id": "1", "doctor_commission_pct": "60", "test_ids": [str(T["CBC"])]})
check(q1("select doctor_commission_pct from visits where id=?", v)[0] == 10, "technician edit cannot set commission %")
v, _ = visit(own, name="Both", referral_type="Hospital", hospital_id="1", doctor_id="1", test_ids=[str(T["TFT"])])
post(own, "/commissions/mark", {"items": [f"doctor:{v}"], "action": "paid"}, page="/commissions")
row = tuple(q1("select doctor_commission_paid_on is not null, hospital_commission_paid_on is null from visits where id=?", v))
check(row == (1, 1), "paying the doctor leaves the hospital commission unpaid")
csv = own.get("/commissions.csv?party=hospital").data.decode()
check("City Care" in csv and "Dr. Ref" not in csv, "commission CSV filtered by party")
post(own, f"/visits/{v}/delete", page=f"/visits/{v}")
check(q1("select count(*) from visits where id=?", v)[0] == 0 and "Both" not in own.get("/commissions").data.decode(),
      "deleting a visit removes its commission entries")
d = own.get("/").data.decode()
today_net = db().execute("select coalesce(sum(net_amount),0), coalesce(sum(paid_amount),0) from visits where substr(visit_date,1,10)=?",
                         (date.today().isoformat(),)).fetchone()
check(f"{today_net[0]:,.2f}" in d and f"{today_net[1]:,.2f}" in d, "dashboard billed / collected today are correct")
fut = (date.today() + timedelta(days=3)).isoformat() + "T09:00"
v, _ = visit(own, name="Future", test_ids=[str(T["HB"])], visit_date=fut)
check(v is not None and q1("select visit_date from visits where id=?", v)[0].startswith(fut[:10]), "future visit date allowed")
check(own.get(f"/visits?from={fut[:10]}&to={fut[:10]}").data.decode().count("Future") >= 1, "visit date filter")

# refused registration keeps what the user ticked
r = post(own, "/visits/new", {"name": "Sticky Form", "referral_type": "Doctor", "doctor_id": "1", "discount": "10",
         "paid_amount": "99999", "clinical_notes": "fever 3 days", "test_ids": [str(T["CBC"]), str(T["LFT"])]})
h = r.data.decode()
ticked = re.findall(r'name="test_ids" value="(\d+)"[^>]*checked', h)
check(set(ticked) == {str(T["CBC"]), str(T["LFT"])}, "after a refused save, ticked tests stay ticked")
check('value="1" data-pct="10"' in h and re.search(r'<option value="1" data-pct="10"[^>]*selected', h) is not None,
      "after a refused save, the doctor stays selected")
check("fever 3 days" in h and 'value="10"' in h, "after a refused save, notes and discount stay filled")
# an old visit (yesterday) can still be edited
v_old, _ = visit(own, name="Yesterday Visit", test_ids=[str(T["HB"])])
yday = (date.today() - timedelta(days=1)).isoformat() + " 10:30:00"
c0 = connect(); c0.execute("update visits set visit_date=? where id=?", (yday, v_old)); c0.commit(); c0.close()
eh = own.get(f"/visits/{v_old}/edit").data.decode()
check('min="' not in re.search(r'<input type="datetime-local"[^>]*>', eh).group(0), "editing an old visit: date box not blocked")
r = post(own, f"/visits/{v_old}/edit", {"patient_id": str(q1("select patient_id from visits where id=?", v_old)[0]),
         "referral_type": "Self", "visit_date": yday[:16].replace(" ", "T"), "test_ids": [str(T["HB"]), str(T["ESR"])]})
check(r.status_code == 302 and q1("select count(*) from visit_tests where visit_id=?", v_old)[0] == 2
      and q1("select visit_date from visits where id=?", v_old)[0].startswith(yday[:10]), "old visit edited, its date kept")
r = post(own, f"/visits/{v_old}/edit", {"patient_id": str(q1("select patient_id from visits where id=?", v_old)[0]),
         "referral_type": "Self", "visit_date": "2020-01-01T10:00", "test_ids": [str(T["HB"])]})
check(b"cannot be a previous date" in r.data, "old visit cannot be moved to an earlier date")

# ================================================================== D. results and flags
print("D. results")
v, _ = visit(own, name="Flags Female", age="35", gender="Female",
             test_ids=[str(T[c]) for c in ["CBC", "LFT", "DENGUE", "URINE", "ESR", "PRL", "FSH"]])
P = {r[0]: r[1] for r in db().execute("select p.name, p.id from parameters p join visit_tests vt on vt.test_id=p.test_id where vt.visit_id=?", (v,))}
form = {f"p_{P['Platelet Count']}": "1,20,000", f"p_{P['Total W.B.C. Count']}": "9,800", f"p_{P['Haemoglobin']}": "<5",
        f"p_{P['Dengue NS1 Antigen']}": "Positive", f"p_{P['Dengue IgG']}": "negative", f"p_{P['S.G.O.T.']}": "34",
        f"p_{P['E.S.R. - 60 mts']}": "45", f"p_{P['Prolactin']}": "25", f"p_{P['FSH']}": "30", f"p_{P['Colour']}": "Red",
        "action": "complete"}
check(post(own, f"/visits/{v}/results", form).status_code == 302, "results with commas, '<5', text saved")
F = {r[0]: r[1] for r in db().execute("select p.name, r.flag from results r join parameters p on p.id=r.parameter_id where r.visit_id=?", (v,))}
check(F["Platelet Count"] == "L", "1,20,000 read as a number and flagged low")
check(F["Total W.B.C. Count"] == "", "9,800 within upto 10,000")
check(F["Haemoglobin"] == "", "'<5' does not crash and is not flagged")
check(F["Dengue NS1 Antigen"] == "A" and F["Dengue IgG"] == "", "Positive flagged; 'negative' (lower case) normal")
check(F["S.G.O.T."] == "H", "female SGOT limit 31 used")
check(F["E.S.R. - 60 mts"] == "" and F["FSH"] == "" and F["Colour"] == "", "no flag where there is no range (ESR, FSH, urine)")
check(F["Prolactin"] == "H", "female prolactin above 23.1 flagged")
t = own.get(f"/visits/{v}/report.pdf").data
check(t[:4] == b"%PDF", "female report PDF")
v2_, _ = visit(own, name="Baby Months", age="6", age_unit="Months", gender="Male", test_ids=[str(T["TSH"]), str(T["PRL"])])
P2 = {r[0]: r[1] for r in db().execute("select p.name, p.id from parameters p join visit_tests vt on vt.test_id=p.test_id where vt.visit_id=?", (v2_,))}
post(own, f"/visits/{v2_}/results", {f"p_{P2['TSH']}": "9", f"p_{P2['Prolactin']}": "40", "action": "complete"})
check(all(f == "" for (f,) in db().execute("select flag from results where visit_id=?", (v2_,))), "6-month-old: adult hormone ranges not applied")
check(b"See age-wise table below" in own.get(f"/visits/{v2_}/results").data, "child results page points to the age table")
v3_, _ = visit(own, name="Male Ranges", age="40", gender="Male", test_ids=[str(T["LFT"])])
P3 = {r[0]: r[1] for r in db().execute("select p.name, p.id from parameters p join visit_tests vt on vt.test_id=p.test_id where vt.visit_id=?", (v3_,))}
post(own, f"/visits/{v3_}/results", {f"p_{P3['S.G.O.T.']}": "34", f"p_{P3['Gamma GT (GGT)']}": "50", "action": "complete"})
F3 = {r[0]: r[1] for r in db().execute("select p.name, r.flag from results r join parameters p on p.id=r.parameter_id where r.visit_id=?", (v3_,))}
check(F3["S.G.O.T."] == "" and F3["Gamma GT (GGT)"] == "", "male: SGOT 34 and GGT 50 within male ranges")

# ================================================================== E. editing the catalog safely
print("E. catalog editing")
vb, _ = visit(own, name="Baso Result", test_ids=[str(T["CBC"])])
pb = q1("select p.id from parameters p where p.test_id=? and p.name='Basophils'", T["CBC"])[0]
post(own, f"/visits/{vb}/results", {f"p_{pb}": "1", "action": "complete"})
cbc_params = db().execute("select id, name, unit, ref_low, ref_high from parameters where test_id=? and active=1 order by sort_order", (T["CBC"],)).fetchall()
keep = [p for p in cbc_params if p["name"] != "Basophils"]
f = {"code": "CBC", "name": "Complete Blood Count (CBC)", "category": "Haematology", "price": "500", "active": "1",
     "pid": [str(p["id"]) for p in keep], "pname": [p["name"] for p in keep], "unit": [p["unit"] or "" for p in keep],
     "low": ["" if p["ref_low"] is None else str(p["ref_low"]) for p in keep],
     "high": ["" if p["ref_high"] is None else str(p["ref_high"]) for p in keep]}
for k in ["lowf", "highf", "text", "normal", "options", "adult"]:
    f[k] = [""] * len(keep)
post(own, f"/tests/{T['CBC']}/edit", f)
check(q1("select active from parameters where test_id=? and name='Basophils'", T["CBC"])[0] == 0, "removed parameter with past results is hidden, not deleted")
check(q1("select count(*) from results r join parameters p on p.id=r.parameter_id where p.name='Basophils'")[0] > 0, "past Basophils results kept")
check(b"Basophils" not in own.get(f"/visits/{visit(own, name='New CBC', test_ids=[str(T['CBC'])])[0]}/results").data,
      "new visits no longer ask for the removed parameter")
r = post(own, "/tests/new", {"code": "CUST1", "name": "Custom Panel", "category": "Biochemistry", "price": "300", "active": "1",
         "pid": [""], "pname": ["Custom Value"], "unit": ["mg/dl"], "low": ["10"], "high": ["20"], "lowf": ["5"], "highf": ["15"],
         "text": [""], "normal": [""], "options": [""], "adult": ["1"],
         "report_note": "Custom table\nGroup | Range\nAdults | 10-20"})
cust = q1("select id, report_note from tests where code='CUST1'")
check(cust and "Adults | 10-20" in cust[1], "new test with female range, adults-only and note saved")
v, _ = visit(own, name="Custom Female", age="30", gender="Female", test_ids=[str(cust[0])])
pc = q1("select id from parameters where test_id=?", cust[0])[0]
post(own, f"/visits/{v}/results", {f"p_{pc}": "18", "action": "complete"})
check(q1("select flag from results where visit_id=?", v)[0] == "H", "custom test uses its female range (5-15)")
check(own.get(f"/visits/{v}/report.pdf").data[:4] == b"%PDF", "custom note table prints")
post(own, "/packages/1/edit", {"code": "PKG-FEVER", "name": "Fever Profile", "price": "999", "test_ids": [str(T["CBC"])]})
check(q1("select active from packages where id=1")[0] == 0 and b"Fever Profile" not in own.get("/visits/new").data,
      "inactive package hidden from registration")

# ================================================================== F. licence in the shipped build (no key bundled)
print("F. licence (shipped build)")
check(lic.status({})["state"] == "off" and not lic.status({})["blocks_new_visits"], "no key bundled: licensing off, nothing blocked")
check(b"Licensing not enabled" in own.get("/settings/licence").data, "licence page explains licensing is off")
r = post(own, "/settings/licence", {"licence_text": "garbage"}, follow_redirects=True)
check(b"not a valid licence" in r.data, "junk licence text refused")

# ================================================================== G. backup edge cases
print("G. backup")
post(own, "/backup", {"backup_dir": "", "backup_keep": "1"})
check(q1("select value from settings where key='backup_keep'")[0] == "3", "backups to keep: minimum 3")
post(own, "/backup", {"backup_dir": "", "backup_keep": "100000"})
check(q1("select value from settings where key='backup_keep'")[0] == "365", "backups to keep: maximum 365")
post(own, "/backup/now", page="/backup")
bad = os.path.join(os.environ["BALAJI_DATA_DIR"], "backups", "balaji_backup_20000101_000000.db")
open(bad, "wb").write(b"this is not a database")
r = post(own, "/backup/restore", {"name": os.path.basename(bad), "where": "This PC", "confirm": "RESTORE"},
         page="/backup", follow_redirects=True)
check(b"damaged" in r.data and q1("select count(*) from visits")[0] > 5, "damaged backup file refused, data untouched")
os.remove(bad)
r = own.get("/backup/download?name=balaji.db&where=This PC")
check(r.status_code == 404, "only real backup files can be downloaded")

# ================================================================== H. branding and login page
print("H. branding")
from PIL import Image
b = io.BytesIO(); Image.new("RGB", (300, 150), (10, 20, 120)).save(b, "PNG"); b.seek(0)
own.post("/settings/branding", data={"csrf_token": tok(own, "/settings"), "kind": "logo", "image": (b, "l.png")},
         content_type="multipart/form-data")
lp = anon.get("/login").data.decode()
src = re.search(r'<img src="([^"]+)"', lp).group(1)
check(anon.get(src).status_code == 200, "custom logo visible on the login page (before login)")
own.post("/settings/branding/logo/delete", data={"csrf_token": tok(own, "/settings")})
check(b"sb_logo.png" in anon.get("/login").data, "login page falls back to the built-in logo")

print(f"\n{len(OK)} passed, {len(FAIL)} failed")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if FAIL else 0)
