# MDC — Mobile Data Controller

**Version:** 1.0-beta.build.260812

MDC is a Linux desktop traffic manager that helps you control Wi‑Fi data usage. When you connect to a specified hotspot, you declare how much traffic you intend to use for that session; MDC monitors the actual traffic and disconnects the Wi‑Fi automatically once the limit is reached. It also supports monthly quota reset, generates monthly usage reports, and offers a multi‑language interface (including Classical Chinese).

---

## Features

- **Session‑based declaration** – declare your expected traffic (in GB) each time you connect to a monitored SSID.
- **Real‑time traffic monitoring** – uses `iptables` to count bytes accurately.
- **Automatic disconnection** – disconnects Wi‑Fi when your declared limit is reached.
- **Monthly quota system** – each SSID can have a monthly total; remaining quota is reset on the 1st of every month.
- **Monthly usage report** – generates a bar chart comparing declared vs. actual usage (PNG format) on the 1st.
- **Multi‑language support** – currently includes English (US/UK), Simplified/Traditional Chinese (Mainland, Hong Kong, Taiwan), and Classical Chinese (`lzh`). Third‑party language packs can be installed.
- **CLI management tool** – `mdc-cli` for configuring SSIDs, changing settings, managing language packs, etc.
- **Systemd user service** – runs in the background, automatically starts when you log in.

---

## Installation

### Debian/Ubuntu (`.deb` package)

Download the `.deb` package and install it with `apt`:

```bash
sudo apt install ./mdc_1.0-beta.build.260812_amd64.deb
```

The package will install the following:
- `/usr/bin/mdc` – main GUI/daemon
- `/usr/bin/mdc-cli` – command‑line interface
- `/usr/bin/mdc-launcher` – wrapper script for automatic `DISPLAY` detection
- `/usr/share/mdc/lang/` – default language files
- `/usr/share/mdc/mdc.service` – systemd user service template

After installation, the `postinst` script will automatically copy the service file to `~/.config/systemd/user/` for the current user and set proper ownership.

> **Note**: The first run will launch a **setup wizard** to configure your language, network interface, SSIDs, monthly quotas, and report folder.

---

## Dependencies

The `.deb` package automatically installs the following required packages (if not already present):

- `python3-tk`, `python3-matplotlib`, `python3-pandas`, `python3-easygui`
- `iptables`, `network-manager`, `wireless-tools`, `libnotify-bin`
- `sudo`, `procps`, `ssh-askpass | zenity`

---

## Quick Start

1. **Install** the `.deb` package as above.
2. **Run** `mdc` for the first time – the setup wizard will appear.
   - Choose your preferred language.
   - Enter your wireless interface (e.g., `wlan0`, `wlp2s0`).
   - Add each SSID (hotspot name) you want to monitor and its **monthly quota** (in GB).
   - Decide whether to generate monthly reports and select the folder.
3. After finishing the wizard, MDC will run in the background.
4. **Connect** to one of the monitored SSIDs – a dialog will pop up asking you to declare the traffic you expect to use for that session.
5. **Enter** the amount (in GB) and click OK. MDC will start monitoring.
6. When the declared amount is reached, Wi‑Fi will be disconnected automatically.

---

## Configuration Files

All configuration files are stored in the XDG user directories:

| File | Purpose |
|------|---------|
| `~/.config/mdc/config.json` | Main settings: language, report toggle, report path, network interface |
| `~/.config/mdc/ssids.json` | List of SSIDs and their total monthly quotas |
| `~/.config/mdc/ssid_month.json` | Remaining quota for the current month |
| `~/.config/mdc/installed.list` | List of third‑party language pack codes (maintained by `mdc-cli`) |
| `~/.local/share/mdc/flow_data.csv` | Recorded traffic usage per session |
| `~/.local/share/mdc/logs/mdc.log` | Rotated logs (max 5MB, 3 backups) |
| `~/.local/share/mdc/reports/` | PNG reports named `report_YYYY-MM.png` |

---

## Command‑Line Interface (`mdc-cli`)

The CLI tool provides management functions without the GUI.

```
mdc-cli command [options]
```

### Commands

| Command | Description |
|---------|-------------|
| `show_config` | Display current configuration (language, report mode, SSID list, quotas, and usage). |
| `add_ssid -s <SSID> -q <quota>` | Add a new SSID with a monthly quota (GB). |
| `del_ssid -s <SSID>` | Remove an SSID from the list. |
| `change_quota -s <SSID> -q <quota>` | Change the monthly quota for an SSID (resets used data). |
| `change_lang -l <lang_code>` | Switch the UI language (e.g., `zh-cn`, `fr`). Must be installed. |
| `change_report` | Toggle monthly report generation (on/off). |
| `change_report_path -p <path>` | Change the folder where reports are saved. |
| `change_interface -i <interface>` | Change the wireless interface name (e.g., `wlan0`). |
| `install_lang -f <file> -n <name> -c <code>` | Install a third‑party language pack (requires root). |
| `remove_lang -c <code>` | Uninstall a third‑party language pack (requires root). |
| `show_lang` | List all available languages and installed third‑party packs. |
| `help` | Show help message. |

### Examples

```bash
# Show current config
mdc-cli show_config

# Add a new hotspot
mdc-cli add_ssid -s "MyPhone" -q 10

# Change language to French
sudo mdc-cli install_lang -f fr.json -n "Français" -c fr
mdc-cli change_lang -l fr
```

> **Note**: Commands that modify system files (`install_lang`, `remove_lang`) require `sudo` because they write to `/usr/share/mdc/lang`.

---

## Systemd User Service

MDC is designed to run as a **user service**, starting automatically when you log in.

- **Service file**: `~/.config/systemd/user/mdc.service` (copied during installation)
- **Start/stop/status**:
  ```bash
  systemctl --user start mdc.service
  systemctl --user stop mdc.service
  systemctl --user status mdc.service
  ```
- **Enable at login** (already done after installation):
  ```bash
  systemctl --user enable mdc.service
  ```
- **View logs**:
  ```bash
  journalctl --user -u mdc.service -f
  ```

If you ever need to reinstall the service manually, copy `/usr/share/mdc/mdc.service` to `~/.config/systemd/user/` and run:
```bash
systemctl --user daemon-reload
systemctl --user enable --now mdc.service
```

---

## Language Support

MDC ships with the following default languages:

| Language | Code |
|----------|------|
| English (US) | `en-us` |
| English (UK) | `en-uk` |
| Simplified Chinese (Mainland) | `zh-cn` |
| Traditional Chinese (Hong Kong) | `zh-hk` |
| Traditional Chinese (Taiwan) | `zh-tw` |
| Classical Chinese | `lzh` |

### Installing Third‑Party Language Packs

1. Prepare a JSON file following the schema of the built‑in language files (must contain `"lang_version": 1.0` and all required keys).
2. Install it with:
   ```bash
   sudo mdc-cli install_lang -f /path/to/language.json -n "Display Name" -c xx
   ```
3. Switch to the new language:
   ```bash
   mdc-cli change_lang -l xx
   ```

Language files are stored in `/usr/share/mdc/lang/`. User‑installed languages are tracked in `/etc/mdc/installed.list` (for root‑installed) or `~/.config/mdc/installed.list` (if installed without sudo, currently not supported – root required).

---

## Troubleshooting

### Service doesn’t start automatically
- Check ownership of `~/.config/systemd` – it must belong to your user:
  ```bash
  sudo chown -R $USER:$USER ~/.config/systemd
  ```
- Reload and restart:
  ```bash
  systemctl --user daemon-reload
  systemctl --user enable --now mdc.service
  ```

### `DISPLAY` not set correctly
The launcher script (`/usr/bin/mdc-launcher`) automatically detects your `DISPLAY` by scanning all processes of the current user. If it still fails, you can manually set it in the service file by adding:
```ini
Environment=DISPLAY=:0
```
and restart the service.

### `iptables` commands require password
MDC uses `sudo -A` with `ssh-askpass` to ask for the password graphically. Make sure `ssh-askpass` (or `zenity`) is installed.

### No traffic is counted
- Verify your wireless interface name is correct in `~/.config/mdc/config.json`.
- Check that `iptables` rules are created:
  ```bash
  sudo iptables -L TRAFFIC_LIMIT -v -n -x
  ```
- Look for errors in the log: `~/.local/share/mdc/logs/mdc.log`.

---

## Uninstallation

```bash
sudo apt remove mdc
```

This will remove the binaries, language files, and the service template. Your personal configuration and data (`~/.config/mdc/`, `~/.local/share/mdc/`) will **not** be removed automatically; you can delete them manually if desired.

---

## License

MDC is released under the MIT License.

---

## Contributing

Issues and pull requests are welcome. Please ensure your contributions are compatible with the project’s style and licensing.

---

Enjoy controlling your mobile data with MDC!