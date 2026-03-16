"""
任务队列管理模块
限制并发转换数量，防止服务器过载
"""

import asyncio
from collections import deque
from time import time
from typing import Optional


class TaskQueue:
    """任务队列，限制同时进行的转换任务数量"""

    def __init__(self, max_concurrent: int = 2):
        """
        初始化任务队列

        Args:
            max_concurrent: 最大并发数，默认2
        """
        self.max_concurrent = max_concurrent
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.waiting_users: deque = deque()  # 等待中的用户ID
        self.active_tasks: set = set()  # 正在执行的用户ID
        self.avg_task_time: float = 30.0  # 平均任务时间（秒），会自动调整
        self.task_times: deque = deque(maxlen=10)  # 最近10次任务时间，用于计算平均值
        self._lock = asyncio.Lock()

    def get_queue_status(self) -> dict:
        """
        获取队列状态

        Returns:
            {
                "active": 正在执行的任务数,
                "waiting": 等待中的用户数,
                "est_seconds": 预计等待秒数,
                "est_text": 预计等待时间文本
            }
        """
        waiting = len(self.waiting_users)
        active = len(self.active_tasks)
        est_seconds = waiting * self.avg_task_time

        # 格式化时间文本
        if est_seconds < 60:
            est_text = f"约 {int(est_seconds)} 秒"
        else:
            minutes = int(est_seconds // 60)
            seconds = int(est_seconds % 60)
            est_text = f"约 {minutes} 分 {seconds} 秒"

        return {
            "active": active,
            "waiting": waiting,
            "est_seconds": est_seconds,
            "est_text": est_text,
        }

    def is_queue_full(self) -> bool:
        """检查是否需要排队"""
        return len(self.active_tasks) >= self.max_concurrent

    async def acquire(self, user_id: int) -> bool:
        """
        获取执行权，可能需要等待

        Args:
            user_id: 用户ID

        Returns:
            True 表示成功获取
        """
        async with self._lock:
            # 如果用户已经在队列中，不重复添加
            if user_id in self.waiting_users or user_id in self.active_tasks:
                return False
            self.waiting_users.append(user_id)

        # 等待信号量
        await self.semaphore.acquire()

        async with self._lock:
            # 从等待队列移除，加入活跃集合
            if user_id in self.waiting_users:
                self.waiting_users.remove(user_id)
            self.active_tasks.add(user_id)

        return True

    def release(self, user_id: int, task_time: Optional[float] = None):
        """
        释放执行权

        Args:
            user_id: 用户ID
            task_time: 本次任务耗时（秒），用于更新平均时间
        """
        # 从活跃集合移除
        self.active_tasks.discard(user_id)

        # 释放信号量
        self.semaphore.release()

        # 更新平均任务时间
        if task_time and task_time > 0:
            self.task_times.append(task_time)
            if self.task_times:
                self.avg_task_time = sum(self.task_times) / len(self.task_times)

    def remove_from_waiting(self, user_id: int):
        """从等待队列中移除用户（用于取消等待）"""
        if user_id in self.waiting_users:
            self.waiting_users.remove(user_id)

    def is_user_busy(self, user_id: int) -> bool:
        """检查用户是否正在转换或等待中"""
        return user_id in self.active_tasks or user_id in self.waiting_users

    def get_user_busy_message(self) -> str:
        """获取用户正忙提示消息"""
        return "⏳ *任务进行中*\n\n你有一个转换任务正在处理中\n请等待完成后再操作哦～"


# 全局任务队列实例
task_queue = TaskQueue(max_concurrent=2)


def get_queue_message() -> str:
    """获取排队提示消息"""
    status = task_queue.get_queue_status()

    if status["waiting"] == 0 and status["active"] < task_queue.max_concurrent:
        return ""  # 不需要排队

    msg = (
        "⏳ *排队中*\n\n"
        f"🔄 正在处理：*{status['active']}* 个任务\n"
        f"👥 前方等待：*{status['waiting']}* 人\n"
        f"⏱ 预计：*{status['est_text']}*\n\n"
        "请稍等，不要重复操作哦～"
    )
    return msg
