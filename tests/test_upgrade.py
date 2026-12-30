"""An install already in use (patients exist) gets new catalog items on update, and keeps its own data."""
import os, sys, tempfile, shutil
TMP = tempfile.mkdtemp(prefix="balaji_upgrade_")
os.environ["BALAJI_DATA_DIR"] = TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from balaji import db as dbm

dbm.init_db()
c = dbm.connect()
# simulate an older (v2) install the lab has been using for a month
lft = c.execute("select id from tests where code='LFT'").fetchone()[0]
c.execute("delete from parameters where test_id=? and name like '%GGT%'", (lft,))
c.execute("delete from parameters where test_id=(select id from tests where code='GGT')")
c.execute("delete from tests where code='GGT'")
c.execute("update tests set price=777 where code='CBC'")                       # lab's own price change
c.execute("update tests set price=900, name='Dengue (IgG / IgM / NS1 Ag)' where code='DENGUE'")
c.execute("insert into patients(patient_no,name,created_at) values ('P-1','Old Patient','2026-12-01')")
c.execute("insert into doctors(name,commission_pct,created_at) values ('Dr. Old',12,'2026-12-01')")
c.execute("insert into visits(visit_no,patient_id,visit_date,created_at) values ('BL-1',1,'2026-12-01','2026-12-01')")
c.execute("update settings set value='2' where key='catalog_version'")
c.commit(); c.close()

dbm.init_db()                                                                     # what happens when the new version starts
c = dbm.connect()
ok = []
def check(cond, msg):
    assert cond, msg; ok.append(msg)
check(c.execute("select count(*) from visits").fetchone()[0] == 1, "existing visits kept")
check(c.execute("select name from doctors").fetchone()[0] == "Dr. Old", "existing doctors kept")
check(c.execute("select price from tests where code='CBC'").fetchone()[0] == 777, "lab's own price changes kept")
check(c.execute("select price from tests where code='DENGUE'").fetchone()[0] == 1300, "Dengue updated to 1300")
check(c.execute("select count(*) from parameters where test_id=? and name like '%GGT%'", (lft,)).fetchone()[0] == 1,
      "GGT added to LFT")
check(c.execute("select price from tests where code='GGT'").fetchone()[0] == 300, "GGT test added")
check(c.execute("select value from settings where key='catalog_version'").fetchone()[0] == "3", "catalog version 3")
dbm.init_db()                                                                     # running again changes nothing
check(c.execute("select count(*) from parameters where name like '%GGT%'").fetchone()[0] == 2, "upgrade runs only once")
print(f"ALL {len(ok)} UPGRADE CHECKS PASSED")
shutil.rmtree(TMP, ignore_errors=True)
