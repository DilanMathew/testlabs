"""
Automatic backups to the lab PC and, if set, to a folder the lab chooses (another drive, a USB drive or a
cloud-synced folder): once a day, and after every completed report.
"""
import glob
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta

from . import db as dbm

PREFIX = "balaji_backup_"
REPORT = "_report.db"            # ending of the backups taken after a completed report
RECENT_REPORTS = 20              # so many of those are kept, plus the last one of each day
_lock = threading.Lock()
_report_waiting = threading.Event()


def _keep(conn):
    try:
        return max(int(dbm.get_settings(conn).get("backup_keep") or 30), 3)
    except ValueError:
        return 30


def _unquote(text):
    """Windows "Copy as path" puts quotes around the path."""
    return (text or "").strip().strip("\"'\u201c\u201d").strip()


def clean_folder(text):
    """The folder path as typed or pasted by the user -> a usable path ('' = none). ValueError if it cannot be one."""
    path = _unquote(text)
    if not path:
        return ""
    if re.fullmatch(r"[A-Za-z]:", path):
        path += "\\"
    if not os.path.isabs(path):
        raise ValueError("Type the full folder path, for example D:\\Backup Data")
    path = os.path.normpath(path)
    if os.path.normcase(path) in (os.path.normcase(dbm.DATA_DIR), os.path.normcase(dbm.LOCAL_BACKUP_DIR)):
        raise ValueError("That is the software's own folder. Choose a different folder.")
    return path


def folders(conn):
    """[(label, path)] the backup is written to. The external folder may be missing (USB unplugged)."""
    out = [("This PC", dbm.LOCAL_BACKUP_DIR)]
    ext = _unquote(dbm.get_settings(conn).get("backup_dir"))
    if ext:
        out.append(("External", ext))
    return out


def _verify(path):
    """True only for a readable, undamaged Balaji database file."""
    try:
        c = sqlite3.connect(path)
    except sqlite3.Error:
        return False
    try:
        ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        c.execute("SELECT COUNT(*) FROM visits").fetchone()
        c.execute("SELECT COUNT(*) FROM settings").fetchone()
        return ok
    except sqlite3.Error:
        return False
    finally:
        c.close()


def _prune(folder, keep):
    """Keep the last `keep` daily/manual backups. Of the many taken after reports, keep the newest ones and the
    last one of each day for `keep` days, so a busy day never pushes out the older days."""
    files = sorted(glob.glob(os.path.join(folder, PREFIX + "*.db")), reverse=True)
    reports = [f for f in files if f.endswith(REPORT)]
    old = [f for f in files if not f.endswith(REPORT)][keep:]
    days = set()
    for i, f in enumerate(reports):
        day = os.path.basename(f)[len(PREFIX):len(PREFIX) + 8]
        if i >= RECENT_REPORTS and (day in days or len(days) >= keep):
            old.append(f)
        else:
            days.add(day)
    old += glob.glob(os.path.join(folder, PREFIX + "*.db.part*"))      # left behind by a power cut
    for f in old:
        try:
            os.remove(f)
        except OSError:
            pass


def _write(conn, path):
    """Write and check the backup under a temporary name first: a half-written file never looks like a backup."""
    part = path + ".part"
    try:
        dest = sqlite3.connect(part)
        try:
            conn.backup(dest)
        finally:
            dest.close()
        if not _verify(part):
            raise OSError("Backup file failed its integrity check")
        for attempt in range(10):
            try:
                os.replace(part, path)
                break
            except PermissionError:              # a virus scanner can hold a new file for a moment
                if attempt == 9:
                    raise
                time.sleep(0.3)
    finally:
        if os.path.exists(part):
            os.remove(part)


def run_backup(reason="auto"):
    """Back up to every configured folder. Returns a list of (label, path_or_None, error_or_None)."""
    with _lock:
        if reason == "report":
            _report_waiting.clear()              # reports completed from now on need the next backup
        conn = dbm.connect()
        try:
            ts = dbm.now()
            ending = REPORT if reason == "report" else ".db"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            keep = _keep(conn)
            results = []
            for label, folder in folders(conn):
                try:
                    parent = os.path.dirname(os.path.normpath(folder)) or folder
                    if label == "External" and not os.path.isdir(folder) and not os.path.isdir(parent):
                        raise OSError("Backup drive/folder not found - is the USB drive plugged in?")
                    os.makedirs(folder, exist_ok=True)
                    path = os.path.join(folder, f"{PREFIX}{stamp}{ending}")
                    n = 1
                    while os.path.exists(path):          # never overwrite an existing backup
                        n += 1
                        path = os.path.join(folder, f"{PREFIX}{stamp}_{n}{ending}")
                    _write(conn, path)
                    _prune(folder, keep)
                    results.append((label, path, None))
                except Exception as e:  # noqa: BLE001 - report any failure to the user
                    results.append((label, None, str(e)))
            for label, path, err in results:
                key = "local" if label == "This PC" else "external"
                if err:
                    dbm.set_setting(f"backup_{key}_error", f"{ts}: {err}", conn)
                else:
                    dbm.set_setting(f"backup_{key}_last", ts, conn)
                    dbm.set_setting(f"backup_{key}_error", "", conn)
            if reason != "report" or any(e for _, _, e in results):    # one line per patient would flood the log
                conn.execute("INSERT INTO audit_log(ts, username, action, details) VALUES (?,?,?,?)",
                             (ts, None, "backup_" + reason,
                              "; ".join(f"{l}: {'OK' if not e else e}" for l, _, e in results)))
            conn.commit()
            return results
        finally:
            conn.close()


def after_report():
    """Back up in the background after a completed report, so the technician does not wait for it.
    Reports completed while one is still waiting to start share it. Returns the thread (None = shared)."""
    if _report_waiting.is_set():
        return None
    _report_waiting.set()

    def work():
        try:
            run_backup("report")
        except Exception as e:  # noqa: BLE001
            print("Backup error:", e)
    t = threading.Thread(target=work, name="report-backup", daemon=True)
    t.start()
    return t


def list_backups(conn):
    out = []
    for label, folder in folders(conn):
        for f in sorted(glob.glob(os.path.join(folder, PREFIX + "*.db")), reverse=True):
            try:
                st = os.stat(f)
            except OSError:
                continue
            out.append(dict(where=label, path=f, name=os.path.basename(f), size_kb=round(st.st_size / 1024),
                            when=datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")))
    return out


def restore(path):
    """Replace the live database with a backup (after taking a safety backup of the current data)."""
    if not _verify(path):
        raise ValueError("That backup file is damaged and cannot be restored.")
    # Load the chosen backup into memory first, so the safety backup below (which may prune
    # old files) can never touch the copy being restored.
    mem = sqlite3.connect(":memory:")
    src = sqlite3.connect(path)
    src.backup(mem)
    src.close()
    run_backup("before_restore")
    with _lock:
        live = dbm.connect()
        # backup settings describe this PC (USB folder, last backup times), not the restored data: keep them
        keep = live.execute("SELECT key, value FROM settings WHERE key LIKE 'backup_%'").fetchall()
        try:
            mem.backup(live)
            for k, v in keep:
                live.execute("INSERT INTO settings(key, value) VALUES (?,?) "
                             "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
            live.commit()
        finally:
            mem.close()
            live.close()
    conn = dbm.connect()
    dbm.migrate(conn)
    conn.commit()
    conn.close()


def status(settings):
    """Health summary used on the dashboard and backup page."""
    def age_hours(ts):
        if not ts:
            return None
        return (datetime.now() - datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600

    local_age = age_hours(settings.get("backup_local_last"))
    ext_age = age_hours(settings.get("backup_external_last"))
    problems = []
    if local_age is None or local_age > 48:
        problems.append("No backup on this PC in the last 2 days.")
    if settings.get("backup_dir") and (ext_age is None or ext_age > 48):       # the folder is optional
        problems.append(f"No backup in {_unquote(settings['backup_dir'])} in the last 2 days. "
                        + (settings.get("backup_external_error") or ""))
    return dict(ok=not problems, problems=problems,
                local_last=settings.get("backup_local_last"), external_last=settings.get("backup_external_last"))


def _due(conn):
    """Which backup is needed now: "auto" (the daily one), "report" (the software was closed before the backup
    of the last completed report was finished) or None."""
    settings = dbm.get_settings(conn)
    last = settings.get("backup_local_last")
    if not last or datetime.now() - datetime.strptime(last, "%Y-%m-%d %H:%M:%S") > timedelta(hours=23):
        return "auto"
    if settings.get("backup_after_report") == "1" and conn.execute(
            "SELECT 1 FROM visits WHERE reported_at > ? AND reported_at <= ? LIMIT 1", (last, dbm.now())).fetchone():
        return "report"
    return None


def start_scheduler(check_every_seconds=1800):
    """Background thread: backup at start-up if due, then once a day while the app runs."""
    def loop():
        time.sleep(20)
        while True:
            try:
                conn = dbm.connect()
                due = _due(conn)
                conn.close()
                if due:
                    run_backup(due)
            except Exception as e:  # noqa: BLE001
                print("Backup error:", e)
            time.sleep(check_every_seconds)
    t = threading.Thread(target=loop, name="backup-scheduler", daemon=True)
    t.start()
    return t
