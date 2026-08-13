#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 网络流量管制 - Mobile Data Controller (MDC)
# 功能：连接热点时申报流量，从月度配额扣除，监控并断网，生成月度报告
# 版本：1.0-beta-260810

import subprocess
import tkinter as tk
import tkinter.messagebox as messagebox
import tkinter.ttk as ttk
import tkinter.filedialog as filedialog
import matplotlib
import pandas as pd
import json
import logging
import logging.handlers
import sys
import os
import datetime
import matplotlib.pyplot as plt
import threading
import time
from pathlib import Path
import easygui as g
import matplotlib.font_manager as fm

# ================ 路径管理工具函数 ================

def get_config_dir():
    xdg_config = os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config'))
    config_dir = os.path.join(xdg_config, 'mdc')
    os.makedirs(config_dir, exist_ok=True)
    return config_dir

def get_data_dir():
    xdg_data = os.environ.get('XDG_DATA_HOME', os.path.expanduser('~/.local/share'))
    data_dir = os.path.join(xdg_data, 'mdc')
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

# ================ 加载配置 ================

def load_config():
    config_path = os.path.join(get_config_dir(), 'config.json')
    try:
        with open(config_path, 'r', encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None

# ================ 命令行参数解析 ================

debug = False
if len(sys.argv) > 1 and "--debug" in sys.argv:
    debug = True

# ================ 日志系统 ================

def setup_logging():
    log_dir = os.path.join(get_data_dir(), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, 'mdc.log')

    handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=5*1024*1024, backupCount=3
    )
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if debug else logging.INFO)
    root_logger.addHandler(handler)

    if debug:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        root_logger.addHandler(console)

setup_logging()

# ================ 加载语言资源 ================

def load_language(config):
    lang_dir = "/usr/share/mdc/lang"
    lang_map_path = os.path.join(lang_dir, 'lang_map.json')
    try:
        with open(lang_map_path, 'r', encoding='utf-8') as f:
            lang_map = json.load(f)
        logging.info("Language mapping loaded successfully.")
    except FileNotFoundError:
        logging.fatal("Language mapping file lang_map.json not found. Exiting.")
        sys.exit(1)

    lang_code = config.get('language', 'en-us')
    lang_file = os.path.join(lang_dir, f'{lang_code}.json')
    try:
        with open(lang_file, 'r', encoding='utf-8') as f:
            lang = json.load(f)
        logging.info(f"Language file {lang_code}.json loaded successfully.")
        if float(lang.get("lang_version")) < 1.0:
            fallback = os.path.join(lang_dir, 'en-us.json')
            with open(fallback, 'r', encoding='utf-8') as f:
                lang = json.load(f)
            logging.error(f"Language file {lang_code}.json version too low. Falling back to English.")
    except FileNotFoundError:
        fallback = os.path.join(lang_dir, 'en-us.json')
        with open(fallback, 'r', encoding='utf-8') as f:
            lang = json.load(f)
        logging.error(f"Language file {lang_code}.json not found. Falling back to English.")
    return lang, lang_map

# ================ 首次运行向导 ================

class FirstRun:
    def __init__(self, master, lang, lang_map):
        self.master = master
        self.lang = lang
        self.lang_map = lang_map
        self.master.title("Mobile Data Controller - First Run")
        self.master.geometry("800x400")
        self.master.resizable(False, False)

        self.config = {
            "language": "en-us",
            "every_month_report": "true",
            "report_path": os.path.join(get_data_dir(), 'reports'),
            "interface": "wlan0",
            "first_run": "true"
        }
        self.ssids = {}   # {"SSID": monthly_quota_GB, ...}
        self.ssid = None

        self.step = 0
        self.frame = tk.Frame(master, bg='#f0f2f5')
        self.frame.pack(fill=tk.BOTH, expand=True)
        self.show_step()

    def show_step(self):
        if self.step == 0:
            self.set_lang()
        elif self.step == 1:
            self.set_interface()
        elif self.step == 2:
            self.set_ssid()
        elif self.step == 3:
            self.set_max(self.ssid)
        elif self.step == 4:
            self.set_report()
        elif self.step == 5:
            self.set_report_path()
        elif self.step == 6:
            self.finish()

    def set_lang(self):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_lang.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_lang.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        lang_list = ttk.Combobox(self.frame, values=list(self.lang_map.keys()))
        lang_list.place(relx=0.5, rely=0.4, anchor=tk.CENTER)
        lang_list.set("English (US)")

        def next_step(selected_lang):
            if selected_lang in self.lang_map:
                self.config["language"] = self.lang_map[selected_lang]
                logging.info(f"Language set to {self.config['language']}.")
                # 加载新语言以更新界面
                try:
                    lang_dir = "/usr/share/mdc/lang"
                    with open(os.path.join(lang_dir, f"{self.config['language']}.json"), 'r', encoding='utf-8') as f:
                        new_lang = json.load(f)
                    self.lang = new_lang
                    logging.info(f"Language file {self.config['language']}.json loaded successfully.")
                except FileNotFoundError:
                    messagebox.showerror("Error", f"Language file {self.config['language']}.json not found.")
                    logging.error(f"Language file {self.config['language']}.json not found.")
                    return
            else:
                messagebox.showerror("Error", self.lang["mdc:firstrun.set_lang.next_step.error"])
                logging.error(f"Selected language '{selected_lang}' is not supported.")
                return
            self.step += 1
            self.show_step()

        btn = tk.Button(self.frame, text=self.lang["next"], command=lambda: next_step(lang_list.get()))
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def set_interface(self):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_interface.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_interface.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        entry = tk.Entry(self.frame, width=40)
        entry.insert(0, "wlan0")
        entry.place(relx=0.5, rely=0.4, anchor=tk.CENTER)

        def next_step():
            iface = entry.get().strip()
            if iface:
                self.config["interface"] = iface
                logging.info(f"Network interface set to {iface}.")
                self.step += 1
                self.show_step()
            else:
                messagebox.showerror("Error", self.lang["mdc:firstrun.set_interface.next_step.error"])
                logging.error("No interface entered.")

        btn = tk.Button(self.frame, text=self.lang["next"], command=next_step)
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def set_ssid(self):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_ssid.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_ssid.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        entry = tk.Entry(self.frame, width=40)
        entry.place(relx=0.5, rely=0.4, anchor=tk.CENTER)

        def next_step():
            ssid = entry.get()
            if 1 <= len(ssid) <= 32:
                self.ssid = ssid
                logging.info(f"SSID '{ssid}' added to the list.")
                self.step += 1
                self.show_step()
            else:
                messagebox.showerror("Error", self.lang["mdc:firstrun.set_ssid.next_step.error"])
                logging.error(f"Invalid SSID format entered: {ssid}")

        btn = tk.Button(self.frame, text=self.lang["next"], command=next_step)
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def set_max(self, ssid):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_max.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_max.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        entry = tk.Entry(self.frame, width=40)
        entry.place(relx=0.5, rely=0.4, anchor=tk.CENTER)

        def next_step():
            val = entry.get()
            try:
                int_val = int(val)
                if int_val > 0:
                    self.ssids[ssid] = int_val
                    logging.info(f"Max flow for {ssid} set to {int_val} GB.")
                    self.step += 1
                    self.show_step()
                else:
                    messagebox.showerror("Error", self.lang["mdc:firstrun.set_max.next_step.error"])
                    logging.error(f"Invalid max flow value: {val}")
            except ValueError:
                messagebox.showerror("Error", self.lang["mdc:firstrun.set_max.next_step.error"])
                logging.error(f"Invalid max flow value: {val}")

        btn = tk.Button(self.frame, text=self.lang["next"], command=next_step)
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def set_report(self):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_report.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_report.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        report_var = tk.StringVar(value="true")
        tk.Radiobutton(self.frame, text=self.lang["mdc:firstrun.set_report.yes"],
                       variable=report_var, value="true", bg='#f0f2f5').place(relx=0.4, rely=0.4, anchor=tk.CENTER)
        tk.Radiobutton(self.frame, text=self.lang["mdc:firstrun.set_report.no"],
                       variable=report_var, value="false", bg='#f0f2f5').place(relx=0.6, rely=0.4, anchor=tk.CENTER)

        def next_step():
            self.config["every_month_report"] = report_var.get()
            logging.info(f"Monthly report set to {self.config['every_month_report']}.")
            self.step += 1
            self.show_step()

        btn = tk.Button(self.frame, text=self.lang["next"], command=next_step)
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def set_report_path(self):
        if self.config["every_month_report"] == "false":
            logging.info("Monthly report disabled, skipping path setup.")
            self.step += 1
            self.show_step()
            return

        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_report_path.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.set_report_path.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        entry = tk.Entry(self.frame, width=40)
        entry.insert(0, self.config["report_path"])
        entry.place(relx=0.5, rely=0.4, anchor=tk.CENTER)

        def browse():
            path = filedialog.askdirectory()
            if path:
                entry.delete(0, tk.END)
                entry.insert(0, path)

        btn_browse = tk.Button(self.frame, text=self.lang["mdc:firstrun.set_report_path.browse"], command=browse)
        btn_browse.place(relx=0.8, rely=0.4, anchor=tk.CENTER)

        def next_step(path):
            if path:
                self.config["report_path"] = path
                logging.info(f"Report path set to {path}.")
                self.step += 1
                self.show_step()
            else:
                messagebox.showerror("Error", self.lang["mdc:firstrun.set_report_path.next_step.error"])
                logging.error("No report path selected.")

        btn = tk.Button(self.frame, text=self.lang["next"], command=lambda: next_step(entry.get()))
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

    def finish(self):
        for widget in self.frame.winfo_children():
            widget.destroy()
        tk.Label(self.frame, text=self.lang["mdc:firstrun.finish.title"],
                 font=("Arial", 16), bg='#f0f2f5').pack(pady=10)
        tk.Label(self.frame, text=self.lang["mdc:firstrun.finish.description"],
                 font=("Arial", 12), bg='#f0f2f5').pack(pady=10)

        self.config["first_run"] = "false"

        config_dir = get_config_dir()
        config_path = os.path.join(config_dir, 'config.json')
        with open(config_path, 'w', encoding="utf-8") as f:
            json.dump(self.config, f, indent=4, ensure_ascii=False)
        logging.info(f"Configuration saved to {config_path}")

        ssids_path = os.path.join(config_dir, 'ssids.json')
        with open(ssids_path, 'w', encoding="utf-8") as f:
            json.dump(self.ssids, f, indent=4, ensure_ascii=False)
        logging.info(f"SSID list saved to {ssids_path}")

        # 保存月度配额副本（每月1号重置时会从 ssids.json 复制）
        month_path = os.path.join(config_dir, 'ssid_month.json')
        with open(month_path, 'w', encoding="utf-8") as f:
            json.dump(self.ssids, f, indent=4, ensure_ascii=False)
        logging.info(f"Monthly quota file created at {month_path}")

        def ok():
            self.master.destroy()

        btn = tk.Button(self.frame, text=self.lang["mdc:firstrun.finish.finish"], command=ok)
        btn.place(relx=0.5, rely=0.6, anchor=tk.CENTER)

# ================ 主程序类 ================

class MDCmain:
    def __init__(self, master, config, lang):
        self.master = master
        self.config = config
        self.lang = lang
        self.active_session = False          # 是否有活跃监控
        self._monitor_loop_running = False   # 监控循环是否已启动
        self._declaration_in_progress = False # 弹窗锁
        self._cooldown_until = 0
        self.master.title("Mobile Data Controller")
        self.master.geometry("800x600")
        self.master.resizable(False, False)
        self.master.withdraw()  # 隐藏主窗口

        self.frame = tk.Frame(master, bg='#f0f2f5')
        self.frame.pack(fill=tk.BOTH, expand=True)

        self.interface = config.get('interface', 'wlan0')
        self.check_ssid()

    def check_ssid(self):
        """检查SSID，每月1号重置配额，连接热点时启动申报流程"""
        # 加载 SSID 列表（总配额）
        ssids_path = os.path.join(get_config_dir(), 'ssids.json')
        try:
            with open(ssids_path, 'r', encoding="utf-8") as f:
                self.total_quota = json.load(f)
            logging.info("Total quota loaded from ssids.json.")
        except FileNotFoundError:
            logging.fatal("ssids.json not found. Exiting.")
            sys.exit(1)

        # 加载月度剩余配额
        month_path = os.path.join(get_config_dir(), 'ssid_month.json')
        try:
            with open(month_path, 'r', encoding="utf-8") as f:
                self.month_quota = json.load(f)
            logging.info("Monthly quota loaded from ssid_month.json.")
        except FileNotFoundError:
            # 若文件不存在，从总量复制一份
            self.month_quota = self.total_quota.copy()
            with open(month_path, 'w', encoding="utf-8") as f:
                json.dump(self.month_quota, f, indent=4, ensure_ascii=False)
            logging.info("Created monthly quota file from total quota.")

        # 每月1号重置月度配额
        today = datetime.datetime.now()
        if today.day == 1:
            last_month = today.replace(day=1) - datetime.timedelta(days=1)
            month_str = last_month.strftime("%Y-%m")
            report_dir = os.path.join(get_data_dir(), 'reports')
            reset_file = os.path.join(report_dir, month_str)
            if subprocess.run(["cat", reset_file]).returncode != 0:
                # 生成上个月报告
                if self.config.get("every_month_report", "true") == "true":
                    os.makedirs(report_dir, exist_ok=True)
                    report_path = os.path.join(report_dir, f"report_{month_str}.png")
                    if not os.path.exists(report_path):
                        self.generate_report(report_path)
                    else:
                        logging.info(f"Monthly report for {month_str} already exists.")

                # 检查是否已重置
                logging.info("First day of month, resetting monthly quota from total.")
                self.month_quota = self.total_quota.copy()
                with open(month_path, 'w', encoding="utf-8") as f:
                    json.dump(self.month_quota, f, indent=4, ensure_ascii=False)
                with open(reset_file, "w", encoding="utf-8") as f:
                    f.write("Monthly quota reset.")
                logging.info("Monthly quota reset.")
            else:
                logging.info("This month's limit has been reset, no need to reset it again.")
        else:
            logging.info("Today is not the 1st, no reset.")

        # 获取当前 SSID
        try:
            result = subprocess.run(["iwgetid", "-r"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            current_ssid = result.stdout.strip()
            if not current_ssid:
                logging.warning("No Wi-Fi SSID found.")
                current_ssid = None
            else:
                logging.info(f"Current connected SSID: {current_ssid}")
        except Exception as e:
            logging.error(f"Failed to get current SSID: {e}")
            current_ssid = None

        # 若当前 SSID 在管制列表中，启动申报流程
        if current_ssid and current_ssid in self.total_quota:
            logging.info(f"SSID '{current_ssid}' is in control list. Starting declaration.")
            self.ask_and_start(current_ssid)
        else:
            logging.info(f"SSID '{current_ssid}' not in control list. No action.")
        # 启动持续监控循环（仅一次）
        if not self._monitor_loop_running:
            self._monitor_loop_running = True
            threading.Thread(target=self._ssid_monitor_loop, daemon=True).start()

    def _ssid_monitor_loop(self):
        """持续检测SSID，若连接到管制热点且无活跃会话则弹窗"""
        while True:
            try:
                current = self._get_current_ssid()
                if current and current in self.total_quota:
                    if not self.active_session:
                        logging.info(f"Detected SSID '{current}' in control list, starting declaration.")
                        self.master.after(0, lambda c=current: self.ask_and_start(c))
                        logging.debug("Declaration process triggered from monitor loop.")
            except Exception as e:
                logging.error(f"SSID monitor loop error: {e}")
            time.sleep(1)

    def ask_and_start(self, ssid):
        """
        弹窗让用户输入本次要使用的流量（GB），检查月度剩余，扣除后启动监控。
        若用户取消或输入无效，则不启动。
        """
        logging.debug(f"ask_and_start called for SSID '{ssid}'.")
        # 检查冷却期
        if time.time() < self._cooldown_until:
            logging.info("In cooldown period, ignoring declaration request.")
            return

        # 检查是否已有弹窗
        if self._declaration_in_progress:
            logging.info("Declaration dialog already in progress, ignoring new request.")
            return

        # 检查是否有活跃监控
        if self.active_session:
            logging.info("Active session exists, ignoring new declaration request.")
            return

        # 获取剩余配额
        remaining_gb = self.month_quota.get(ssid, 0)
        logging.debug(f"Remaining quota for {ssid}: {remaining_gb} GB")
        if remaining_gb <= 0:
            g.msgbox(
                msg=f"SSID '{ssid}' has no remaining quota for this month.",
                title=self.lang.get("mdc:mdcmain.ask_and_start.warning_title", "Warning"),
                ok_button="OK"
            )
            logging.warning(f"Remaining quota for {ssid} is 0, skipping.")
            return

        # 设置弹窗进行中标志
        self._declaration_in_progress = True
        try:
            msg = (f"SSID: {ssid}\n"
                f"{self.lang.get('mdc:mdcmain.ask_and_start.remaining', 'Remaining')}: {remaining_gb:.2f} GB\n"
                f"{self.lang.get('mdc:mdcmain.ask_and_start.input_prompt', 'Please enter the flow usage for this session (GB):')}")
            # 使用 enterbox 获取输入
            input_str = g.enterbox(
                msg=msg,
                title=self.lang.get("mdc:mdcmain.ask_and_start.input_title", "Declare Flow Usage"),
                default="",
                strip=True
            )
            # 用户取消或关闭窗口
            if input_str is None:
                logging.info("User cancelled declaration.")
                # 设置冷却期，避免立即再次弹窗
                self._cooldown_until = time.time() + 2
                # 异步断网
                self.master.after(100, self._disconnect_wifi)
                return

            # 验证输入
            try:
                declared_gb = float(input_str)
                if declared_gb <= 0:
                    g.msgbox(
                        msg=self.lang.get("mdc:mdcmain.ask_and_start.invalid_input", "Please enter a positive number."),
                        title=self.lang.get("mdc:mdcmain.ask_and_start.error_title", "Error"),
                        ok_button="OK"
                    )
                    return
                if declared_gb > remaining_gb:
                    g.msgbox(
                        msg=f"{self.lang.get('mdc:mdcmain.ask_and_start.exceeds_limit', 'Exceeds remaining quota')} ({remaining_gb:.2f} GB).",
                        title=self.lang.get("mdc:mdcmain.ask_and_start.error_title", "Error"),
                        ok_button="OK"
                    )
                    return
            except ValueError:
                g.msgbox(
                    msg=self.lang.get("mdc:mdcmain.ask_and_start.invalid_input", "Please enter a positive number."),
                    title=self.lang.get("mdc:mdcmain.ask_and_start.error_title", "Error"),
                    ok_button="OK"
                )
                return

            # 扣除月度配额
            self.month_quota[ssid] -= declared_gb
            month_path = os.path.join(get_config_dir(), 'ssid_month.json')
            with open(month_path, 'w', encoding="utf-8") as f:
                json.dump(self.month_quota, f, indent=4, ensure_ascii=False)
            logging.info(f"Declared {declared_gb} GB for {ssid}, remaining: {self.month_quota[ssid]:.2f} GB")

            # 启动监控线程
            declared_bytes = int(declared_gb * 1024 * 1024 * 1024)
            self.declare_flow(ssid, declared_bytes)
        finally:
            # 清除弹窗标志
            self._declaration_in_progress = False

    def declare_flow(self, ssid, limit_bytes):
        def monitor():
            self.active_session = True
            try:
                self._setup_iptables()
                logging.info(f"Started monitoring SSID '{ssid}' with limit {limit_bytes/1024/1024/1024:.2f} GB.")
                active = True
                used_bytes = 0
                while active:
                    current = self._get_current_ssid()
                    if current != ssid:
                        logging.info(f"SSID changed from '{ssid}' to '{current}', ending session.")
                        active = False
                        break
                    used_bytes = self._get_iptables_bytes()
                    if used_bytes >= limit_bytes:
                        logging.warning(f"Traffic limit exceeded! Used {used_bytes/1024/1024:.2f} MB, limit {limit_bytes/1024/1024/1024:.2f} GB.")
                        # 先记录流量（使用当前 used_bytes，不用重新读取）
                        self._record_flow(ssid, used_bytes)
                        # 然后断网
                        self._disconnect_wifi()
                        active = False
                        break
                    logging.debug(f"[{ssid}] Used: {used_bytes/1024/1024:.1f} MB / {limit_bytes/1024/1024/1024:.1f} GB")
                    time.sleep(5)

                if active is False and used_bytes < limit_bytes:
                    # 正常结束（SSID变化），记录当前已用
                    self._record_flow(ssid, used_bytes)
                    try:
                        subprocess.run([
                            "notify-send",
                            self.lang.get("mdc:notification.title", "Traffic Manager"),
                            self.lang.get("mdc:MDCmain.declare_flow.monitor.finish_record", "The connected network changed, stopping the data measurement.")
                        ], check=False)
                    except:
                        pass
                    logging.info(f"Session ended normally. Recorded {used_bytes} bytes.")
            finally:
                self.active_session = False
                self._cleanup_iptables()
                logging.info("Monitor thread finished.")
        t = threading.Thread(target=monitor, daemon=True)
        t.start()

    # ---------- 辅助方法（保持不变） ----------
    def _get_current_ssid(self):
        try:
            result = subprocess.run(["iwgetid", "-r"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            logging.debug(f"iwgetid output: {result.stdout.strip()}")
            return result.stdout.strip() or None
        except:
            return None

    def get_env(self):
        """复制env并修改返回"""
        env = os.environ.copy()
        env['SUDO_ASKPASS'] = "/usr/bin/ssh-askpass"
        return env

    def _setup_iptables(self):
        chain = "TRAFFIC_LIMIT"
        iface = self.interface
        env = self.get_env()
        # 清除旧规则（忽略错误）
        subprocess.run(["sudo", "-A", "iptables", "-D", "OUTPUT", "-o", iface, "-j", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-D", "INPUT", "-i", iface, "-j", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-F", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-X", chain], stderr=subprocess.DEVNULL, env=env)
        # 创建新链
        subprocess.run(["sudo", "-A", "iptables", "-N", chain], check=True, env=env)
        # 添加一条 ACCEPT 规则，使链有计数器
        subprocess.run(["sudo", "-A", "iptables", "-A", chain, "-j", "ACCEPT"], check=True, env=env)
        # 跳转流量到该链
        subprocess.run(["sudo", "-A", "iptables", "-I", "OUTPUT", "-o", iface, "-j", chain], check=True, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-I", "INPUT", "-i", iface, "-j", chain], check=True, env=env)
        # 清空计数器
        subprocess.run(["sudo", "-A", "iptables", "-Z", chain], check=True, env=env)
        logging.info("iptables rules set up.")

    def _cleanup_iptables(self):
        chain = "TRAFFIC_LIMIT"
        iface = self.interface
        env = self.get_env()
        subprocess.run(["sudo", "-A", "iptables", "-D", "OUTPUT", "-o", iface, "-j", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-D", "INPUT", "-i", iface, "-j", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-F", chain], stderr=subprocess.DEVNULL, env=env)
        subprocess.run(["sudo", "-A", "iptables", "-X", chain], stderr=subprocess.DEVNULL, env=env)
        logging.info("iptables rules cleaned up.")

    def _get_iptables_bytes(self):
        chain = "TRAFFIC_LIMIT"
        env = self.get_env()
        try:
            output = subprocess.check_output(
                ["sudo", "-A", "iptables", "-L", chain, "-v", "-n", "-x"],
                stderr=subprocess.DEVNULL, text=True, env=env
            )
            for line in output.splitlines():
                # 跳过标题行
                if "Chain" in line or "pkts" in line:
                    continue
                # 规则行：分割后取第二个字段（bytes）
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        return int(parts[1])
                    except ValueError:
                        continue
            return 0
        except Exception:
            return 0

    def _disconnect_wifi(self):
        iface = self.interface
        try:
            subprocess.run(["nmcli", "device", "disconnect", iface], check=True)
            logging.warning("Wi-Fi disconnected due to traffic limit.")
            try:
                subprocess.run([
                    "notify-send",
                    self.lang.get("mdc:notification.title", "Traffic Manager"),
                    self.lang.get("mdc:notification.message", "Traffic limit exceeded. Wi-Fi disconnected.")
                ], check=False)
            except:
                pass
        except Exception as e:
            logging.error(f"Failed to disconnect Wi-Fi: {e}")

    def _record_flow(self, ssid, bytes_used):
        csv_path = os.path.join(get_data_dir(), 'flow_data.csv')
        date_str = datetime.datetime.now().strftime("%Y-%m-%d")
        if not os.path.exists(csv_path):
            with open(csv_path, 'w', encoding="utf-8") as f:
                f.write("ssid,date,bytes\n")
        with open(csv_path, 'a', encoding="utf-8") as f:
            f.write(f"{ssid},{date_str},{bytes_used}\n")
        logging.info(f"Recorded flow: SSID={ssid}, bytes={bytes_used}")

    def generate_report(self, report_filename):
        """
        生成月度报告：每个SSID的累计申报流量 vs 累计实际使用流量。
        累计申报 = 总配额 - 当前剩余（从月初至今已申报的总和）
        累计实际 = CSV中该SSID当月全部记录之和
        """

        # 确定报告月份（上个月）
        today = datetime.datetime.now()
        if today.month == 1:
            last_month = today.replace(year=today.year-1, month=12, day=1)
        else:
            last_month = today.replace(month=today.month-1, day=1)
        if last_month.month == 12:
            last_day = last_month.replace(year=last_month.year+1, month=1, day=1) - datetime.timedelta(days=1)
        else:
            last_day = last_month.replace(month=last_month.month+1, day=1) - datetime.timedelta(days=1)
        start_date = last_month.strftime("%Y-%m-%d")
        end_date = last_day.strftime("%Y-%m-%d")

        logging.info(f"Generating report for {start_date} to {end_date}")

        # 读取当月CSV数据
        csv_path = os.path.join(get_data_dir(), 'flow_data.csv')
        try:
            df = pd.read_csv(csv_path)
            df['date'] = pd.to_datetime(df['date']).dt.date
            mask = (df['date'] >= pd.to_datetime(start_date).date()) & (df['date'] <= pd.to_datetime(end_date).date())
            df_month = df.loc[mask]
            if df_month.empty:
                logging.warning("No flow data for last month.")
                # 仍然生成报告，但实际使用为0
                df_month = pd.DataFrame(columns=['ssid', 'bytes'])
        except FileNotFoundError:
            logging.warning("flow_data.csv not found, assuming no data.")
            df_month = pd.DataFrame(columns=['ssid', 'bytes'])
        except Exception as e:
            logging.error(f"Error reading CSV: {e}")
            return

        # 汇总实际使用（按SSID）
        if not df_month.empty:
            actual_usage = df_month.groupby('ssid')['bytes'].sum().reset_index()
            actual_usage['MB'] = actual_usage['bytes'] / (1024 * 1024)
        else:
            actual_usage = pd.DataFrame(columns=['ssid', 'bytes', 'MB'])

        # 加载总配额和当前剩余
        try:
            with open(os.path.join(get_config_dir(), 'ssids.json'), 'r', encoding="utf-8") as f:
                total_quota = json.load(f)
            with open(os.path.join(get_config_dir(), 'ssid_month.json'), 'r', encoding="utf-8") as f:
                month_quota = json.load(f)
        except Exception as e:
            logging.error(f"Failed to load quota files: {e}")
            return

        # 构建绘图数据
        plot_data = []
        for ssid, total_gb in total_quota.items():
            remaining_gb = month_quota.get(ssid, 0)
            declared_gb = total_gb - remaining_gb  # 累计申报（GB）
            # 实际使用（MB -> GB）
            row = actual_usage[actual_usage['ssid'] == ssid]
            actual_gb = row['MB'].iloc[0] / 1024 if not row.empty else 0
            plot_data.append((ssid, declared_gb, actual_gb))

        if not plot_data:
            logging.warning("No data to plot.")
            return

        plot_data.sort(key=lambda x: x[1], reverse=True)

        # 绘图
        fig, ax = plt.subplots(figsize=(10, 6))
        x = range(len(plot_data))
        ssid_names = [item[0] for item in plot_data]
        declared = [item[1] for item in plot_data]
        actual = [item[2] for item in plot_data]

        width = 0.35
        bars1 = ax.bar([i - width/2 for i in x], declared, width, label="Declared (GB)", color='skyblue')
        bars2 = ax.bar([i + width/2 for i in x], actual, width, label="Actual (GB)", color='orange')

        ax.set_xlabel('SSID')
        ax.set_ylabel("Traffic (GB)")
        ax.set_title(f'Monthly Traffic Report ({start_date} ~ {end_date})')
        ax.set_xticks(x)
        ax.set_xticklabels(ssid_names, rotation=30, ha='right')
        ax.legend()

        # 在柱子上显示数值（使用转换后的数值）
        for bar in bars1:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                        f'{height:.4f}', ha='center', va='bottom', fontsize=9)

        for bar in bars2:
            height = bar.get_height()
            if height > 0:
                ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                        f'{height:.4f}', ha='center', va='bottom', fontsize=9)

        # 设置 Y 轴上限，在最高数据之上多留 1 个单位
        max_height = max(max(declared), max(actual))
        ax.set_ylim(0, max_height + 1)   # 下限为 0，上限为最大值 + 1

        plt.tight_layout()
        os.makedirs(os.path.dirname(report_filename), exist_ok=True)
        plt.savefig(report_filename, dpi=150)
        plt.close()
        logging.info(f"Report saved to {report_filename}")
        try:
            subprocess.run([
                "notify-send",
                self.lang.get("mdc:notification.title", "Traffic Manager"),
                self.lang.get("mdc:MDCmain.generate_report.finish_report", "Last month's report has been generated, please check it.")
            ], check=False)
        except:
            pass

# ================ 程序入口 ================

if __name__ == "__main__":
    logging.info("Loading configuration...")
    config = load_config()
    if config is None:
        config = {"language": "en-us", "every_month_report": "true", "first_run": "true"}

    lang, lang_map = load_language(config)

    if config.get("first_run", "true") == "true":
        logging.info("First run detected. Launching setup wizard...")
        root = tk.Tk()
        app = FirstRun(root, lang, lang_map)
        root.mainloop()
    else:
        logging.info("Launching main application...")
        root = tk.Tk()
        app = MDCmain(root, config, lang)
        root.mainloop()