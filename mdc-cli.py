#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Mobile Data Controller CLI
# 版本：1.0-beta-260810

import os
import sys
import subprocess
import argparse
import json
import colorama

colorama.init(autoreset=True)

def fatal(msg):
    print(colorama.Fore.BLACK+colorama.Back.RED+"FATAL: "+msg)

def error(msg):
    print(colorama.Fore.RED+"ERROR: "+msg)

def warning(msg):
    print(colorama.Fore.YELLOW+"Warning: "+msg)

def find_key_by_value(d, target):
    for k, v in d.items():
        if v == target:
            return k
    return None

def y_or_n(msg):
    while msg:
        ret = input(f"{msg} (Y/n)")
        if ret.lower() == "y" or ret.lower() == "yes":
            return True
        elif ret.lower() == "n" or ret.lower() == "no":
            return False
        else:
            pass
    else:
        fatal("Internal program error: the parameter msg cannot be None or False.")
        sys.exit(3)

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

config_path = get_config_dir()
data_path = get_data_dir()
lang_path = "/usr/share/mdc/lang"

def show_config(args):
    # 读取config.json, ssids.json, lang_map.json和ssid_month.json
    try:
        with open(os.path.join(config_path, "config.json"), "r", encoding="utf-8") as f:
            config = json.load(f)
        with open(os.path.join(config_path, "ssids.json"), "r", encoding="utf-8") as f:
            ssids = json.load(f)
        with open(os.path.join(config_path, "ssid_month.json"), "r", encoding="utf-8") as f:
            ssid_month = json.load(f)
        with open(os.path.join(lang_path, "lang_map.json"), "r", encoding="utf-8") as f:
            lang_map = json.load(f)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except:
        fatal("config not found!")
        sys.exit(2)
    # 解析配置
    config_output = f"""MDC Config
----------------------------------
Language: {find_key_by_value(lang_map, config.get("language", "en-us"))} ({config.get("language", "en-us")})
Generate monthly report: {config.get("every_month_report", "NULL")}
Monthly report save path: {config.get("report_path", "~/.local/share/mdc/reports")}
Network Card Name: {config.get("interface", "wlan0")}
----------------------------------

Network
----------------------------------
"""
    print(config_output)
    for key in ssids:
        total = ssids.get(key, 0)
        used = ssid_month.get(key, 0)
        if total < used:
            warning(f"SSID {key} is removed.")
        else:
            print(f"SSID: {key}, Total: {total} GB, Remaining: {used} GB")
    print("----------------------------------")
    sys.exit(0)

def add_ssid(args):
    try:
        new_ssid = {str(args.ssid): int(args.quota)}
        with open(os.path.join(config_path, "ssids.json"), "r", encoding="utf-8") as f:
            ssids = json.load(f)
        ssids.update(new_ssid)
        with open(os.path.join(config_path, "ssids.json"), "w", encoding="utf-8") as f:
            json.dump(ssids, f, indent=4, ensure_ascii=False)
        
        with open(os.path.join(config_path, "ssid_month.json"), "r", encoding="utf-8") as f:
            ssid_month = json.load(f)
        ssid_month.update(new_ssid)
        with open(os.path.join(config_path, "ssid_month.json"), "w", encoding="utf-8") as f:
            json.dump(ssid_month, f, indent=4, ensure_ascii=False)
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except ValueError:
        error("The '-q' option requires an integer")
        sys.exit(4)
    except Exception as e:
        fatal(f"\"ssids.json\" or \"ssid_month.json\" not found!\n{e}")
        sys.exit(2)

def del_ssid(args):
    try:
        with open(os.path.join(config_path, "ssids.json"), "r", encoding="utf-8") as f:
            ssids = json.load(f)
        ssids.pop(args.ssid)
        with open(os.path.join(config_path, "ssids.json"), "w", encoding="utf-8") as f:
            json.dump(ssids, f, indent=4, ensure_ascii=False)
        
        with open(os.path.join(config_path, "ssid_month.json"), "r", encoding="utf-8") as f:
            ssid_month = json.load(f)
        ssid_month.pop(args.ssid)
        with open(os.path.join(config_path, "ssid_month.json"), "w", encoding="utf-8") as f:
            json.dump(ssid_month, f, indent=4, ensure_ascii=False)
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"ssids.json\" or \"ssid_month.json\" not found!\n{e}")
        sys.exit(2)

def change_quota(args):
    if y_or_n("This action will reset the applied data for this SSID. Are you sure you want to continue?"):
        try:
            with open(os.path.join(config_path, "ssids.json"), "r", encoding="utf-8") as f:
                ssids = json.load(f)
            with open(os.path.join(config_path, "ssid_month.json"), "r", encoding="utf-8") as f:
                ssid_month = json.load(f)
            if args.ssid in ssids and args.ssid in ssid_month:
                add_ssid(args)
            else:
                error("This SSID isn't in the list.")
                sys.exit(5)
        except PermissionError:
            new_command_list = sys.argv
            new_command_list.insert(0, "sudo")
            new_command = " ".join(new_command_list)
            error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
            sys.exit(1)
        except Exception as e:
            fatal(f"\"ssids.json\" or \"ssid_month.json\" not found!\n{e}")
            sys.exit(2)
    else:
        print("Exit.")
        sys.exit(0)

def change_lang(args):
    try:
        with open(os.path.join(lang_path, "lang_map.json"), "r", encoding="utf-8") as f:
            lang_map = json.load(f)
        with open(os.path.join(config_path, "config.json"), "r", encoding="utf-8") as f:
            config = json.load(f)
        if find_key_by_value(lang_map, args.language) in lang_map:
            config.update({"language": args.language})
            with open(os.path.join(config_path, "config.json"), "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            sys.exit(0)
        else:
            error(f"Language code {args.language} isn't installed!")
            sys.exit(2)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"lang_map.json\" or \"config.json\" not found!\n{e}")
        sys.exit(2)

def change_report(args):
    try:
        with open(os.path.join(config_path, "config.json"), "r", encoding="utf-8") as f:
            config = json.load(f)
        if config.get("every_month_report") == "true":
            config.update({"every_month_report": "false"})
        elif config.get("every_month_report") == "false":
            config.update({"every_month_report": "true"})
        else:
            warning("\"every_month_report\" isn't true or false. Turn off the report.")
            config.update({"every_month_report": "false"})
        with open(os.path.join(config_path, "config.json"), "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"config.json\" not found!\n{e}")
        sys.exit(2)

def change_report_path(args):
    try:
        with open(os.path.join(config_path, "config.json"), "r", encoding="utf-8") as f:
            config = json.load(f)
        config.update({"report_path": args.path})
        with open(os.path.join(config_path, "config.json"), "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"config.json\" not found!\n{e}")
        sys.exit(2)

def change_interface(args):
    try:
        with open(os.path.join(config_path, "config.json"), "r", encoding="utf-8") as f:
            config = json.load(f)
        config.update({"interface": args.interface})
        with open(os.path.join(config_path, "config.json"), "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"config.json\" not found!\n{e}")
        sys.exit(2)

def install_lang(args):
    try:
        with open(args.file, "r", encoding="utf-8") as f:
            new_lang = json.load(f)
        if float(new_lang.get("lang_version")) < 1.0:
            error("Language file version too low! Must v1.0 or later.")
            sys.exit(6)
        else:
            ret = subprocess.run(["cp", args.file, os.path.join(lang_path, f"{args.language_code}.json")])
            if ret.returncode == 0:
                with open(os.path.join(lang_path, "lang_map.json"), "r", encoding="utf-8") as f:
                    lang_map = json.load(f)
                lang_map.update({args.name: args.language_code})
                with open(os.path.join(lang_path, "lang_map.json"), "w", encoding="utf-8") as f:
                    json.dump(lang_map, f, indent=4, ensure_ascii=False)
                with open(os.path.join(lang_path, "installed.list"), "a+", encoding="utf-8") as f:
                    f.write(f"{args.language_code}\n")
                sys.exit(0)
            else:
                error("File copy failed.")
                sys.exit(7)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"lang_map.json\" not found!\n{e}")
        sys.exit(2)

def remove_lang(args):
    try:
        ret = subprocess.run(["rm", os.path.join(lang_path, f"{args.language_code}.json")])
        if ret.returncode == 0:
            with open(os.path.join(lang_path, "lang_map.json"), "r", encoding="utf-8") as f:
                lang_map = json.load(f)
            lang_map.pop(find_key_by_value(lang_map, args.language_code))
            with open(os.path.join(lang_path, "lang_map.json"), "w", encoding="utf-8") as f:
                json.dump(lang_map, f, indent=4, ensure_ascii=False)
            with open(os.path.join(lang_path, "installed.list"), "r", encoding="utf-8") as f:
                il = f.readlines()
            line = f"{args.language_code}\n"
            if line in il:
                il.remove(line)
            else:
                error(f"Language {args.language_code} not found in installed list.")
                sys.exit(2)
            with open(os.path.join(lang_path, "installed.list"), "w", encoding="utf-8") as f:
                f.writelines(il)
            sys.exit(0)
        else:
            error("File remove failed.")
            sys.exit(7)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"lang_map.json\" or \"installed.list\" not found!\n{e}")
        sys.exit(2)

def show_lang(args):
    try:
        with open(os.path.join(lang_path, "lang_map.json"), "r", encoding="utf-8") as f:
            lang_map = json.load(f)
        if os.path.exists(os.path.join(lang_path, "installed.list")):
            with open(os.path.join(lang_path, "installed.list"), "r", encoding="utf-8") as f:
                il = f.readlines()
        else:
            il = None
        print("All installed\n------------------------------")
        for key in lang_map:
            print(f"{lang_map.get(key)}: {key}")
        print("------------------------------\n\nInstalled third-party languages\n------------------------------")
        if il:
            for item in il:
                print(f"{item.strip()}: {find_key_by_value(lang_map, item.strip())}")
        else:
            print("No third-party languages installed.")
        print("------------------------------")
        sys.exit(0)
    except PermissionError:
        new_command_list = sys.argv
        new_command_list.insert(0, "sudo")
        new_command = " ".join(new_command_list)
        error(f"You may need to use sudo in commands. You can try this:\n{new_command}")
        sys.exit(1)
    except Exception as e:
        fatal(f"\"lang_map.json\" or \"installed.list\" not found!\n{e}")
        sys.exit(2)

def mdc_about(args):
    banner = rf"""
    __  ___      __    _ __        ____        __       
   /  |/  /___  / /_  (_) /__     / __ \____ _/ /_____ _
  / /|_/ / __ \/ __ \/ / / _ \   / / / / __ `/ __/ __ `/
 / /  / / /_/ / /_/ / / /  __/  / /_/ / /_/ / /_/ /_/ / 
/_/  /_/\____/_.___/_/_/\___/  /_____/\__,_/\__/\__,_/  
                                                        
   ______            __             ____         
  / ____/___  ____  / /__________  / / /__  _____
 / /   / __ \/ __ \/ __/ ___/ __ \/ / / _ \/ ___/
/ /___/ /_/ / / / / /_/ /  / /_/ / / /  __/ /    
\____/\____/_/ /_/\__/_/   \____/_/_/\___/_/     
                                                 
Mobile Data Controller version 1.0-beta.build.260812
Auther: Douglas Woods (@Douglas-Woods2023)
GitHub: https://github.com/Douglas-Woods2023/mobile-data-controller
Bug Report: https://github.com/Douglas-Woods2023/mobile-data-controller/issues or xinhaoli2023@outlook.com
License: MIT License
"""
    print(banner)

def main():
    parser = argparse.ArgumentParser(description="Mobile Data Controller CLI")

    subparsers = parser.add_subparsers(dest='command', required=True,
                                       help='可用命令')
    
    # 显示配置
    tmp = subparsers.add_parser("show_config", help="Show your MDC config")

    # 增加管制SSID
    tmp = subparsers.add_parser("add_ssid", help="Add a SSID to list")
    tmp.add_argument("-s", "--ssid", required=True)
    tmp.add_argument("-q", "--quota", required=True)

    # 删除某个管制的SSID
    tmp = subparsers.add_parser("del_ssid", help="Delete a SSID from list")
    tmp.add_argument("-s", "--ssid", required=True)

    # 更改某个SSID的配额
    tmp = subparsers.add_parser("change_quota", help="Change a SSID month quota")
    tmp.add_argument("-s", "--ssid", required=True)
    tmp.add_argument("-q", "--quota", required=True)

    # 更改语言
    tmp = subparsers.add_parser("change_lang", help="Change MDC Language (MDC & MDC Check)")
    tmp.add_argument("-l", "--language", required=True)

    # 每月报告更改
    tmp = subparsers.add_parser("change_report", help="Change MDC month report mode (On or Off)")

    # 更改每月报告存放位置
    tmp = subparsers.add_parser("change_report_path", help="Change MDC month report save path")
    tmp.add_argument("-p", "--path", required=True)

    # 更改网卡名
    tmp = subparsers.add_parser("change_interface", help="Change MDC interface")
    tmp.add_argument("-i", "--interface", required=True)

    # 安装新的第三方语言包
    tmp = subparsers.add_parser("install_lang", help="Install a new language file (need root)")
    tmp.add_argument("-f", "--file", required=True)
    tmp.add_argument("-n", "--name", required=True)
    tmp.add_argument("-c", "--language_code", required=True)

    # 卸载第三方语言包
    tmp = subparsers.add_parser("remove_lang", help="Remove language file (need root)")
    tmp.add_argument("-c", "--language_code", required=True)

    # 显示所有已安装的语言
    tmp = subparsers.add_parser("show_lang", help="Show all installed languages and the language currently in use")

    # 关于
    tmp = subparsers.add_parser("about", help="Show version infomation")

    # 帮助
    tmp = subparsers.add_parser("help", help="Show help message")

    args = parser.parse_args()

    if args.command == "help":
        parser.print_help()
        sys.exit(0)

    # 分发命令
    commands = {
        "show_config": show_config, 
        "add_ssid": add_ssid,
        "del_ssid": del_ssid,
        "change_quota": change_quota,
        "change_lang": change_lang,
        "change_report": change_report,
        "change_report_path": change_report_path,
        "change_interface": change_interface,
        "install_lang": install_lang,
        "remove_lang": remove_lang,
        "show_lang": show_lang, 
        "about": mdc_about
    }
    cmd = args.command
    if cmd in commands:
        commands[cmd](args)
    else:
        print(f"Unknow command: {cmd}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
