import sqlite3

# 连接到数据库
conn = sqlite3.connect('aftersales.db')
cursor = conn.cursor()

# 1. 创建设备故障工单表（原有结构，保持不变）
cursor.execute('''
CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    equipment_model TEXT,
    issue_desc TEXT,
    ai_solution TEXT,
    status TEXT DEFAULT '待处理', -- 状态机：待处理 -> 处理中 -> 已解决
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# 2. 创建系统日志表（原有结构，保持不变）
cursor.execute('''
CREATE TABLE IF NOT EXISTS agent_logs (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    action_type TEXT,
    action_status TEXT
)
''')

# ============================================================
# 3. 新增：工单归属与更新时间（越权校验 / 状态机需要）
#    ALTER TABLE 不支持 IF NOT EXISTS，先查 PRAGMA 再决定加不加
# ============================================================
existing_cols = [r[1] for r in cursor.execute("PRAGMA table_info(tickets)")]
if "operator_id" not in existing_cols:
    cursor.execute("ALTER TABLE tickets ADD COLUMN operator_id TEXT DEFAULT 'legacy'")
if "updated_at" not in existing_cols:
    cursor.execute("ALTER TABLE tickets ADD COLUMN updated_at TIMESTAMP")

# ============================================================
# 4. 新增：工单事件流水（审计日志，append-only）
#    不做 UPDATE/DELETE —— 它是事后追责的唯一依据
# ============================================================
cursor.execute('''
CREATE TABLE IF NOT EXISTS ticket_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL,
    event_type TEXT NOT NULL,      -- create / status_change / reject
    from_status TEXT,
    to_status TEXT,
    operator_id TEXT,
    idem_token TEXT,
    confirm_id TEXT,
    detail TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# ============================================================
# 5. 新增：幂等记录（双层防护的第二层 —— 唯一索引兜底）
#    idem_token 是主键，重复插入直接失败，这是幂等的权威依据
# ============================================================
cursor.execute('''
CREATE TABLE IF NOT EXISTS idempotency_records (
    idem_token TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    target TEXT,
    status TEXT NOT NULL,          -- EXECUTING / DONE / FAILED
    result TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')

# ============================================================
# 6. 新增：高危操作确认单
#    参数以库里这份为准，前端只回传 confirm_id —— 防止参数被篡改
# ============================================================
cursor.execute('''
CREATE TABLE IF NOT EXISTS confirm_records (
    confirm_id TEXT PRIMARY KEY,
    session_id TEXT,
    tool TEXT NOT NULL,
    args_json TEXT NOT NULL,
    state TEXT NOT NULL,           -- pending / confirmed / cancelled / rejected_by_biz / done
    operator_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP
)
''')

conn.commit()
conn.close()

print("✅ 售后 Agent 数据库构建成功！支持状态流转与操作日志追踪。")
print("   新增：operator_id / updated_at 列、ticket_events 审计表、idempotency_records 幂等表、confirm_records 确认单表")
