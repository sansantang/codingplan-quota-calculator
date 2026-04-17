#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API 用量配额监控工具
用于监控 Coding Plan 的 API 请求配额使用情况
支持讯飞星辰 MaaS 平台流控规则：5小时/周/月 三维度流控
按周记录用量（共5周）
"""

import json
import os
import ctypes
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Tuple


# 启用 Windows CMD 的 ANSI 颜色支持
kernel32 = ctypes.windll.kernel32
kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)

# 颜色定义
class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    RESET = '\033[0m'


@dataclass
class QuotaConfig:
    """配额配置"""
    # 套餐时间范围（支付完成时间）
    start_time: str = "2026-04-16 09:14:01"
    end_time: str = "2026-05-17 09:14:01"
    
    # 配额限制
    per_5_hours: int = 1200      # 每5小时最多请求数
    per_week: int = 9000         # 每周最多请求数
    per_month: int = 18000       # 每订阅月最多请求数
    
    # 数据文件路径
    data_file: str = "api_usage.dat"


@dataclass
class UsageData:
    """用量数据 - 直接保存5周用量"""
    used_requests: int = 0           # 已使用请求数（月度总计）
    last_5h_requests: int = 0        # 最近5小时使用量
    last_5h_reset_time: str = ""     # 最近5小时重置时间
    last_week_requests: int = 0      # 本周使用量
    last_week_reset_time: str = ""   # 本周重置时间
    week_1: int = 0                  # 第1周用量
    week_2: int = 0                  # 第2周用量
    week_3: int = 0                  # 第3周用量
    week_4: int = 0                  # 第4周用量
    week_5: int = 0                  # 第5周用量
    last_update: str = ""            # 最后更新时间
    
    def __post_init__(self):
        if not self.last_5h_reset_time:
            self.last_5h_reset_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if not self.last_week_reset_time:
            self.last_week_reset_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if not self.last_update:
            self.last_update = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def get_weekly_usage(self) -> Dict[str, int]:
        """获取每周用量字典"""
        return {
            "week_1": self.week_1,
            "week_2": self.week_2,
            "week_3": self.week_3,
            "week_4": self.week_4,
            "week_5": self.week_5
        }
    
    def set_week_usage(self, week_num: int, usage: int):
        """设置指定周的用量"""
        if week_num == 1:
            self.week_1 = usage
        elif week_num == 2:
            self.week_2 = usage
        elif week_num == 3:
            self.week_3 = usage
        elif week_num == 4:
            self.week_4 = usage
        elif week_num == 5:
            self.week_5 = usage


class APIQuotaMonitor:
    """API 配额监控器"""
    
    def __init__(self, config: Optional[QuotaConfig] = None):
        self.config = config or QuotaConfig()
        self.usage = self._load_usage()
    
    def _load_usage(self) -> UsageData:
        """从文件加载用量数据"""
        if os.path.exists(self.config.data_file):
            try:
                with open(self.config.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return UsageData(**data)
            except Exception as e:
                print(f"[!] 读取数据文件失败: {e}，将创建新数据")
        return UsageData()
    
    def save_usage(self):
        """保存用量数据到文件"""
        self.usage.last_update = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.config.data_file, 'w', encoding='utf-8') as f:
            json.dump(asdict(self.usage), f, ensure_ascii=False, indent=2)
    
    def _parse_datetime(self, time_str: str) -> datetime:
        """解析时间字符串"""
        return datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
    
    def get_current_week_num(self) -> int:
        """获取当前是第几周（从1开始）"""
        start = self._parse_datetime(self.config.start_time)
        now = datetime.now()
        days_diff = (now - start).days
        week_num = days_diff // 7 + 1
        return max(1, min(week_num, 5))  # 限制在1-5周
    
    def get_week_dates(self, week_num: int) -> Tuple[str, str]:
        """获取指定周的起止日期（包含时分）"""
        start = self._parse_datetime(self.config.start_time)
        week_start = start + timedelta(days=(week_num - 1) * 7)
        week_end = min(week_start + timedelta(days=7), self._parse_datetime(self.config.end_time))
        return week_start.strftime("%m-%d %H:%M"), week_end.strftime("%m-%d %H:%M")
    
    def _check_5h_reset(self):
        """检查是否需要重置5小时计数器"""
        reset_time = self._parse_datetime(self.usage.last_5h_reset_time)
        now = datetime.now()
        
        current_hour = now.replace(minute=0, second=0, microsecond=0)
        last_reset_hour = reset_time.replace(minute=0, second=0, microsecond=0)
        
        if current_hour > last_reset_hour:
            if now - reset_time >= timedelta(hours=5):
                self.usage.last_5h_requests = 0
                self.usage.last_5h_reset_time = now.strftime("%Y-%m-%d %H:%M:%S")
                print(f"\n[*] 5小时周期已重置")
    
    def _check_week_reset(self):
        """检查是否需要重置周计数器"""
        reset_time = self._parse_datetime(self.usage.last_week_reset_time)
        now = datetime.now()
        
        days_diff = (now.date() - reset_time.date()).days
        
        if days_diff >= 1 and now.hour >= 8:
            if now - reset_time >= timedelta(days=7):
                self.usage.last_week_requests = 0
                self.usage.last_week_reset_time = now.strftime("%Y-%m-%d %H:%M:%S")
                print(f"\n[*] 周周期已重置")
    
    def add_usage_to_week(self, week_num: int, requests: int):
        """添加用量到指定周"""
        self._check_5h_reset()
        self._check_week_reset()
        
        # 更新月度总量
        self.usage.used_requests += requests
        
        # 更新5小时窗口
        self.usage.last_5h_requests += requests
        
        # 更新周窗口
        self.usage.last_week_requests += requests
        
        # 更新指定周的用量
        self.usage.set_week_usage(week_num, self.usage.get_weekly_usage()[f"week_{week_num}"] + requests)
        
        self.save_usage()
    
    def set_week_usage(self, week_num: int, usage: int):
        """直接设置指定周的用量（覆盖）"""
        if 1 <= week_num <= 5:
            # 计算差值并更新总量
            old_usage = self.usage.get_weekly_usage()[f"week_{week_num}"]
            diff = usage - old_usage
            self.usage.used_requests += diff
            self.usage.set_week_usage(week_num, usage)
            self.save_usage()
            return True
        return False
    
    def _progress_bar(self, percent: float, width: int = 40) -> str:
        """生成进度条
        
        Args:
            percent: 百分比 (0-100)
            width: 进度条总宽度
            
        Returns:
            进度条字符串
        """
        filled = int(width * percent / 100)
        empty = width - filled
        
        # 根据百分比选择颜色
        if percent > 90:
            color = Colors.RED
        elif percent > 75:
            color = Colors.YELLOW
        else:
            color = Colors.GREEN
            
        bar = '█' * filled + '░' * empty
        return f"{color}{bar}{Colors.RESET}"
    
    def get_remaining_days(self) -> int:
        """获取剩余天数"""
        end = self._parse_datetime(self.config.end_time)
        now = datetime.now()
        remaining = (end - now).days
        return max(0, remaining)
    
    def get_elapsed_days(self) -> int:
        """获取已过去天数"""
        start = self._parse_datetime(self.config.start_time)
        now = datetime.now()
        elapsed = (now - start).days
        return max(0, elapsed)
    
    def get_total_days(self) -> int:
        """获取总天数"""
        start = self._parse_datetime(self.config.start_time)
        end = self._parse_datetime(self.config.end_time)
        return (end - start).days
    
    def get_daily_average(self) -> float:
        """获取当前日均使用量"""
        elapsed = self.get_elapsed_days()
        if elapsed == 0:
            return self.usage.used_requests
        return self.usage.used_requests / elapsed
    
    def get_recommended_daily(self) -> float:
        """获取建议的每日使用量"""
        remaining = self.get_remaining_days()
        if remaining == 0:
            return 0
        remaining_quota = self.config.per_month - self.usage.used_requests
        return remaining_quota / remaining
    
    def get_workday_recommendations(self) -> Tuple[float, float]:
        """获取工作日建议用量"""
        remaining_quota = self.config.per_month - self.usage.used_requests
        daily_22 = remaining_quota / 22 if remaining_quota > 0 else 0
        daily_25 = remaining_quota / 25 if remaining_quota > 0 else 0
        return daily_22, daily_25
    
    def get_next_reset_times(self) -> Tuple[str, str]:
        """获取下次重置时间"""
        now = datetime.now()
        next_5h = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        if now.hour < 8:
            next_week = now.replace(hour=8, minute=0, second=0, microsecond=0)
        else:
            next_week = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
        return next_5h.strftime("%m-%d %H:%M"), next_week.strftime("%m-%d %H:%M")
    
    def display_status(self):
        """显示当前状态"""
        self._check_5h_reset()
        self._check_week_reset()
        
        remaining_days = self.get_remaining_days()
        elapsed_days = self.get_elapsed_days()
        total_days = self.get_total_days()
        daily_avg = self.get_daily_average()
        recommended_daily = self.get_recommended_daily()
        daily_22, daily_25 = self.get_workday_recommendations()
        current_week = self.get_current_week_num()
        
        month_percent = (self.usage.used_requests / self.config.per_month) * 100
        week_percent = (self.usage.last_week_requests / self.config.per_week) * 100
        hours5_percent = (self.usage.last_5h_requests / self.config.per_5_hours) * 100
        time_percent = (elapsed_days / total_days) * 100 if total_days > 0 else 0
        
        next_5h_reset, next_week_reset = self.get_next_reset_times()
        weekly = self.usage.get_weekly_usage()
        
        print("\n" + "=" * 70)
        print("                    API 用量配额监控报告")
        print("=" * 70)
        
        print(f"\n[套餐信息]")
        print(f"   支付时间: {self.config.start_time}")
        print(f"   到期时间: {self.config.end_time}")
        print(f"   套餐周期: {total_days} 天")
        print(f"   当前周数: 第 {current_week} 周 / 共 5 周")
        
        print(f"\n[时间进度]")
        print(f"   已用天数: {elapsed_days} 天 ({time_percent:.1f}%)")
        print(f"   剩余天数: {Colors.RED}{Colors.BOLD}{remaining_days} 天{Colors.RESET}")
        
        print(f"\n[月度用量总览]")
        print(f"   总用量:   {self.usage.used_requests:,} / {self.config.per_month:,}")
        print(f"   {self._progress_bar(month_percent)} {month_percent:.1f}%")
        print(f"   剩余额度: {self.config.per_month - self.usage.used_requests:,}")
        
        print(f"\n[每日使用建议]")
        print(f"   当前日均: {daily_avg:.0f} 次/天")
        print(f"   建议日均: {recommended_daily:.0f} 次/天")
        print(f"   22天工作制: 建议每日 ≤ {Colors.GREEN}{daily_22:.0f}{Colors.RESET} 次")
        print(f"   25天工作制: 建议每日 ≤ {Colors.BLUE}{daily_25:.0f}{Colors.RESET} 次")
        
        print(f"\n[流控窗口状态]")
        print(f"   5小时窗口: {self.usage.last_5h_requests} / {self.config.per_5_hours}")
        print(f"   {self._progress_bar(hours5_percent, 30)} {hours5_percent:.1f}%")
        print(f"              下次重置: {next_5h_reset}")
        print(f"   7天窗口:   {self.usage.last_week_requests} / {self.config.per_week}")
        print(f"   {self._progress_bar(week_percent, 30)} {week_percent:.1f}%")
        print(f"              下次重置: {next_week_reset}")
        
        # 周用量明细
        print(f"\n[周用量明细]")
        now = datetime.now()
        current_week_num = self.get_current_week_num()
        for week_num in range(1, 6):
            week_start, week_end = self.get_week_dates(week_num)
            week_usage = weekly[f"week_{week_num}"]
            week_percent = (week_usage / self.config.per_week) * 100
            
            # 确定状态
            start_dt = self._parse_datetime(self.config.start_time) + timedelta(days=(week_num-1)*7)
            end_dt = min(start_dt + timedelta(days=7), self._parse_datetime(self.config.end_time))
            if now < start_dt:
                status = " (未开始)"
                color = Colors.YELLOW
            elif now > end_dt:
                status = ""
                color = Colors.YELLOW
            else:
                status = " <-- 当前"
                color = Colors.GREEN
            
            print(f"   {color}第{week_num}周 ({week_start}~{week_end}): "
                  f"{week_usage:5,} / {self.config.per_week:,} ({week_percent:5.1f}%){status}{Colors.RESET}")
        
        # 警告提示
        print(f"\n[状态提醒]")
        if month_percent > 90:
            print(f"   {Colors.RED}[!] 警告：月度用量已超过 90%！{Colors.RESET}")
        elif month_percent > 75:
            print(f"   {Colors.YELLOW}[>] 注意：月度用量已超过 75%{Colors.RESET}")
        else:
            print(f"   {Colors.GREEN}[OK] 月度用量正常{Colors.RESET}")
            
        if week_percent > 90:
            print(f"   {Colors.RED}[!] 警告：周用量已超过 90%！{Colors.RESET}")
        elif week_percent > 75:
            print(f"   {Colors.YELLOW}[>] 注意：周用量已超过 75%{Colors.RESET}")
        else:
            print(f"   {Colors.GREEN}[OK] 周用量正常{Colors.RESET}")
            
        if hours5_percent > 90:
            print(f"   {Colors.RED}[!] 警告：5小时窗口用量已超过 90%！{Colors.RESET}")
        elif hours5_percent > 75:
            print(f"   {Colors.YELLOW}[>] 注意：5小时窗口用量已超过 75%{Colors.RESET}")
        else:
            print(f"   {Colors.GREEN}[OK] 5小时窗口用量正常{Colors.RESET}")
        
        print(f"\n[数据文件] {self.config.data_file}")
        print(f"   最后更新: {self.usage.last_update}")
        print("=" * 70)


def interactive_mode():
    """交互模式"""
    monitor = APIQuotaMonitor()
    
    while True:
        print("\n" + "=" * 70)
        print("                     API 用量监控工具")
        print("=" * 70)
        print("1. 查看当前状态")
        print("2. 记录用量到当前周")
        print("3. 设置指定周用量")
        print("4. 修改总用量")
        print("5. 重置5小时计数")
        print("6. 重置周计数")
        print("7. 退出")
        print("=" * 70)
        
        choice = input("\n请选择操作 (1-7): ").strip()
        
        if choice == "1":
            monitor.display_status()
            input("\n按 Enter 继续...")
            
        elif choice == "2":
            try:
                amount = int(input("请输入本次使用的请求数: ").strip())
                if amount > 0:
                    current_week = monitor.get_current_week_num()
                    monitor.add_usage_to_week(current_week, amount)
                    print(f"[OK] 已记录 {amount} 次请求到第 {current_week} 周")
                    monitor.display_status()
                else:
                    print("[错误] 用量必须大于0")
            except ValueError:
                print("[错误] 请输入有效的数字")
            input("\n按 Enter 继续...")
            
        elif choice == "3":
            try:
                week_num = int(input("请输入周数 (1-5): ").strip())
                amount = int(input("请输入该周用量: ").strip())
                if 1 <= week_num <= 5 and amount >= 0:
                    monitor.set_week_usage(week_num, amount)
                    print(f"[OK] 第 {week_num} 周用量已设置为 {amount}")
                    monitor.display_status()
                else:
                    print("[错误] 周数必须在1-5之间，用量不能为负数")
            except ValueError:
                print("[错误] 请输入有效的数字")
            input("\n按 Enter 继续...")
            
        elif choice == "4":
            try:
                amount = int(input("请输入新的总用量: ").strip())
                if amount >= 0:
                    monitor.usage.used_requests = amount
                    monitor.save_usage()
                    print(f"[OK] 总用量已更新为 {amount}")
                    monitor.display_status()
                else:
                    print("[错误] 用量不能为负数")
            except ValueError:
                print("[错误] 请输入有效的数字")
            input("\n按 Enter 继续...")
            
        elif choice == "5":
            monitor.usage.last_5h_requests = 0
            monitor.usage.last_5h_reset_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            monitor.save_usage()
            print("[OK] 5小时计数器已重置")
            input("\n按 Enter 继续...")
            
        elif choice == "6":
            monitor.usage.last_week_requests = 0
            monitor.usage.last_week_reset_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            monitor.save_usage()
            print("[OK] 周计数器已重置")
            input("\n按 Enter 继续...")
            
        elif choice == "7":
            print("再见！")
            break
        else:
            print("[错误] 无效选择，请重试")


def quick_add(usage_5h: int):
    """快速添加5小时用量到当前周"""
    monitor = APIQuotaMonitor()
    
    monitor._check_5h_reset()
    monitor._check_week_reset()
    
    current_week = monitor.get_current_week_num()
    monitor.add_usage_to_week(current_week, usage_5h)
    
    print(f"\n[OK] 已记录 5小时用量: {usage_5h} 次 到第 {current_week} 周")
    monitor.display_status()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        try:
            usage = int(sys.argv[1])
            quick_add(usage)
        except ValueError:
            print("[错误] 用法: python api_quota_monitor.py <5小时用量>")
            sys.exit(1)
    else:
        interactive_mode()
