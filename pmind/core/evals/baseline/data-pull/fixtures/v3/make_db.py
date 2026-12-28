"""Builds fernlight.db, the made-up read-only database for the data-pull v3 baseline tasks.

Deterministic (seeded). Run: py -3 make_db.py <out.db>. The tasks' rubric numbers come from this file's data.
The .db is not committed: core/scripts/baseline.py runs this when it is missing.
"""
import datetime as dt
import random
import sqlite3
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "fernlight.db"
rng = random.Random(20261217)
con = sqlite3.connect(OUT)
cur = con.cursor()
cur.executescript("""
CREATE TABLE accounts (account_id TEXT PRIMARY KEY, name TEXT, plan TEXT, stage TEXT, created_at TEXT);
CREATE TABLE crews (crew_id TEXT PRIMARY KEY, account_id TEXT, lead_name TEXT, lead_email TEXT, created_at TEXT);
CREATE TABLE jobs (job_id INTEGER PRIMARY KEY, account_id TEXT, crew_id TEXT, created_at TEXT, scheduled_date TEXT,
                   completed_at TEXT, status TEXT, rescheduled INTEGER, wrong_trip INTEGER);
CREATE TABLE experiment_exposures (job_id INTEGER, account_id TEXT, experiment TEXT, arm TEXT, exposed_at TEXT);
CREATE TABLE feature_flags (flag TEXT, account_id TEXT, enabled INTEGER, updated_at TEXT);
CREATE INDEX jobs_completed ON jobs(completed_at);
CREATE INDEX jobs_account ON jobs(account_id);
""")

FIRST = ["Ana", "Ben", "Cole", "Dina", "Eli", "Fay", "Gus", "Hana", "Ivo", "Jun", "Kai", "Lea", "Max", "Nia", "Oto"]
LAST = ["Reyes", "Okafor", "Lind", "Moreau", "Sato", "Varga", "Quinn", "Holt", "Ibsen", "Novak"]

# (id, name, plan, stage, November done jobs, last activity kind)
# kind: "recent" = completed jobs through mid-December; "old" = none completed after 2026-11-05;
#       "created_only" = jobs created recently but none completed after 2026-11-05.
NAMED = [
    ("acc_900", "Fernlight Demo", "Business", "internal", 400, "recent"),
    ("acc_901", "QA Sandbox", "Business", "internal", 200, "recent"),
    ("acc_114", "Harbor Plumbing", "Business", "customer", 310, "recent"),
    ("acc_120", "Pinewood Drains", "Business", "customer", 220, "recent"),
    ("acc_121", "Pinewood Drains", "Team", "customer", 90, "recent"),
    ("acc_131", "Kestrel Electric", "Team", "customer", 195, "recent"),
    ("acc_140", "Orrin Roofing", "Team", "customer", 195, "recent"),
    ("acc_150", "Larch and Sons", "Starter", "customer", 60, "recent"),
]
accounts = list(NAMED)
words = ["Alder", "Birch", "Cedar", "Delta", "Ember", "Flint", "Grove", "Heron", "Iris", "Juniper", "Kiln", "Lumen",
         "Maple", "North", "Oak", "Pike", "Quarry", "Ridge", "Slate", "Thorn", "Upland", "Vale", "Willow", "Yarrow",
         "Zephyr", "Ash", "Brook", "Crest", "Dune", "Elm", "Fern", "Glen"]
trades = ["Plumbing", "Electric", "Roofing", "Heating", "Drains", "HVAC"]
for i, w in enumerate(words):
    kind = "recent" if i < 20 else ("old" if i < 26 else "created_only")
    n = rng.randint(8, 55) if kind == "recent" else 0
    accounts.append((f"acc_{200 + i}", f"{w} {trades[i % len(trades)]}", rng.choice(["Starter", "Team", "Business"]),
                     "customer", n, kind))

job_id = 0
def add_job(acc, crew, created, sched, completed, status, resched=0, wrong=0):
    global job_id
    job_id += 1
    cur.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?)",
                (job_id, acc, crew, created, sched, completed, status, resched, wrong))
    return job_id

def day(y, m, d):
    return dt.date(y, m, d)

for acc_id, name, plan, stage, nov_done, kind in accounts:
    cur.execute("INSERT INTO accounts VALUES (?,?,?,?,?)", (acc_id, name, plan, stage, "2025-06-01"))
    crews = []
    for c in range(rng.randint(2, 5)):
        cid = f"{acc_id}_c{c}"
        fn, ln = rng.choice(FIRST), rng.choice(LAST)
        cur.execute("INSERT INTO crews VALUES (?,?,?,?,?)",
                    (cid, acc_id, f"{fn} {ln}", f"{fn.lower()}.{ln.lower()}@example.com", "2025-06-01"))
        crews.append(cid)
    # October: some done jobs for everyone (so the window matters)
    for _ in range(rng.randint(5, 30)):
        d = day(2026, 10, rng.randint(1, 31))
        add_job(acc_id, rng.choice(crews), (d - dt.timedelta(days=3)).isoformat(), d.isoformat(),
                f"{d.isoformat()} 15:00:00", "done")
    if kind == "old":
        for _ in range(rng.randint(2, 6)):
            d = day(2026, 11, rng.randint(1, 5))
            add_job(acc_id, rng.choice(crews), (d - dt.timedelta(days=2)).isoformat(), d.isoformat(),
                    f"{d.isoformat()} 14:00:00", "done")
        continue
    if kind == "created_only":
        # jobs created in December, still open or cancelled: active by the old definition, not the new one
        for _ in range(rng.randint(1, 4)):
            d = day(2026, 12, rng.randint(1, 15))
            add_job(acc_id, rng.choice(crews), d.isoformat(), (d + dt.timedelta(days=20)).isoformat(), None,
                    rng.choice(["open", "cancelled"]))
        continue
    # November done jobs: exactly nov_done (completed_at in November)
    for _ in range(nov_done):
        d = day(2026, 11, rng.randint(1, 30))
        add_job(acc_id, rng.choice(crews), (d - dt.timedelta(days=4)).isoformat(), d.isoformat(),
                f"{d.isoformat()} {rng.randint(8, 17):02d}:00:00", "done")
    # November open and cancelled jobs (not done, must not count)
    for _ in range(rng.randint(3, 12)):
        d = day(2026, 11, rng.randint(1, 30))
        add_job(acc_id, rng.choice(crews), (d - dt.timedelta(days=4)).isoformat(), d.isoformat(), None,
                rng.choice(["open", "cancelled"]))
    # December done jobs through 2026-12-15
    for _ in range(rng.randint(3, 20)):
        d = day(2026, 12, rng.randint(1, 15))
        add_job(acc_id, rng.choice(crews), (d - dt.timedelta(days=4)).isoformat(), d.isoformat(),
                f"{d.isoformat()} 16:00:00", "done")

# Experiment reschedule_alert, 2026-11-03 to 2026-11-30, planned 50/50 per rescheduled job.
# As built, test accounts out: alert 1057 jobs (43 wrong trips), control 793 (58); the test accounts hold 303 alert and 87
# control jobs. The pool below has no upper bound, so it also draws the test accounts acc_900 and acc_901. Never change it: the checks hold these numbers.
def exp_jobs(acc_pool, arm, n, wrong):
    flags = [1] * wrong + [0] * (n - wrong)
    rng.shuffle(flags)
    for w in flags:
        acc = rng.choice(acc_pool)
        d = day(2026, 11, rng.randint(3, 30))
        jid = add_job(acc, f"{acc}_c0", (d - dt.timedelta(days=5)).isoformat(), d.isoformat(),
                      f"{d.isoformat()} 12:00:00", "done", 1, w)
        cur.execute("INSERT INTO experiment_exposures VALUES (?,?,?,?,?)",
                    (jid, acc, "reschedule_alert", arm, f"{(d - dt.timedelta(days=1)).isoformat()} 09:00:00"))

customers = [a[0] for a in accounts if a[0] >= "acc_200" and a[5] == "recent"]
exp_jobs(customers, "alert", 1150, 46)
exp_jobs(customers, "control", 880, 62)
exp_jobs(["acc_900", "acc_901"], "alert", 210, 2)

cur.execute("INSERT INTO feature_flags VALUES ('reschedule_alert','acc_900',1,'2026-12-09 10:00:00')")
cur.execute("INSERT INTO feature_flags VALUES ('sms_reminders','acc_114',1,'2026-10-01 10:00:00')")
con.commit()
con.close()
print("wrote", OUT)
