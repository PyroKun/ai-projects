"""验证云端两种典型坏库 + 本地库：启动自检后都能跑看板查询。"""
import sqlite3
import tempfile
from pathlib import Path

from init_db import init_db

Q = "SELECT id, equipment_model, status, operator_id FROM tickets ORDER BY created_at DESC"

d = Path(tempfile.mkdtemp())

# a) 完全空库
p1 = str(d / "empty.db")
init_db(p1)
c = sqlite3.connect(p1)
print("A empty-db cols:", [r[1] for r in c.execute("PRAGMA table_info(tickets)")])
print("A select rows:", len(c.execute(Q).fetchall()))
c.close()

# b) 旧 schema（缺 operator_id / created_at）
p2 = str(d / "old.db")
c = sqlite3.connect(p2)
c.execute("CREATE TABLE tickets (id TEXT PRIMARY KEY, equipment_model TEXT, status TEXT)")
c.commit()
c.close()
init_db(p2)
c = sqlite3.connect(p2)
print("B old-schema cols:", [r[1] for r in c.execute("PRAGMA table_info(tickets)")])
print("B select rows:", len(c.execute(Q).fetchall()))
c.close()

# c) 本地真实库
c = sqlite3.connect("aftersales.db")
print("C local rows:", c.execute("SELECT count(*) FROM tickets").fetchone()[0])
print("C select rows:", len(c.execute(Q).fetchall()))
c.close()
