"""
用户管理模块 - 签到、余额、积分系统
使用 SQLite 存储用户数据
"""
import sqlite3
from datetime import datetime, date
from pathlib import Path

# 数据库文件路径（存放在项目根目录 data/ 下）
DB_PATH = Path(__file__).parent.parent / "data" / "users.db"

def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库表"""
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            credits INTEGER DEFAULT 0,
            total_checkins INTEGER DEFAULT 0,
            total_uses INTEGER DEFAULT 0,
            last_checkin TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

# 启动时初始化数据库
init_db()

def get_or_create_user(user_id: int, username: str = None, first_name: str = None, last_name: str = None) -> dict:
    """获取或创建用户"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 查找用户
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if user:
        # 更新用户信息
        cursor.execute("""
            UPDATE users SET username = ?, first_name = ?, last_name = ?
            WHERE user_id = ?
        """, (username, first_name, last_name, user_id))
        conn.commit()
    else:
        # 创建新用户，默认0次
        cursor.execute("""
            INSERT INTO users (user_id, username, first_name, last_name, credits)
            VALUES (?, ?, ?, ?, 0)
        """, (user_id, username, first_name, last_name))
        conn.commit()
    
    # 重新获取用户信息
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    return dict(user) if user else None

def checkin(user_id: int) -> tuple:
    """
    签到
    返回: (success: bool, message: str, credits: int)
    """
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        return False, "用户不存在", 0
    
    today = date.today().isoformat()
    last_checkin = user['last_checkin']
    
    # 检查今天是否已签到
    if last_checkin == today:
        conn.close()
        return False, "今天已经签到过啦", user['credits']
    
    # 签到成功，增加1次数
    new_credits = user['credits'] + 1
    new_checkins = user['total_checkins'] + 1
    
    cursor.execute("""
        UPDATE users SET credits = ?, total_checkins = ?, last_checkin = ?
        WHERE user_id = ?
    """, (new_credits, new_checkins, today, user_id))
    conn.commit()
    conn.close()
    
    return True, f"签到成功！+1 次数", new_credits

def use_credit(user_id: int) -> bool:
    """
    消耗1次数
    返回: 是否成功
    """
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if not user or user['credits'] <= 0:
        conn.close()
        return False
    
    cursor.execute("""
        UPDATE users SET credits = credits - 1, total_uses = total_uses + 1
        WHERE user_id = ?
    """, (user_id,))
    conn.commit()
    conn.close()
    
    return True

def get_balance(user_id: int) -> dict:
    """获取用户余额信息"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        return {
            'credits': 0,
            'total_checkins': 0,
            'total_uses': 0,
            'last_checkin': None
        }
    
    return {
        'credits': user['credits'],
        'total_checkins': user['total_checkins'],
        'total_uses': user['total_uses'],
        'last_checkin': user['last_checkin']
    }

def add_credits(user_id: int, amount: int) -> tuple:
    """
    管理员添加次数
    返回: (success: bool, new_credits: int)
    """
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        return False, 0
    
    new_credits = user['credits'] + amount
    cursor.execute("UPDATE users SET credits = ? WHERE user_id = ?", (new_credits, user_id))
    conn.commit()
    conn.close()
    
    return True, new_credits

def get_all_users() -> list:
    """获取所有用户（管理员用）"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT user_id, username, first_name, credits, total_checkins, total_uses
        FROM users ORDER BY credits DESC
    """)
    users = cursor.fetchall()
    conn.close()
    
    return [tuple(u) for u in users]
