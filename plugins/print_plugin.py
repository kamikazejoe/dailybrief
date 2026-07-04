"""
Print plugin — sends the generated brief to a printer once it's written.

This plugin has no section content; it hooks the post-generation
deliver(path, config) callback instead of run(config).

Config:
  print:
    method: cups              # cups | windows | network — default: auto-detect by OS
    printer: Office_Laser      # CUPS queue name (method: cups); optional, uses system default if omitted
    host: 192.168.1.50         # printer IP (method: network — raw/JetDirect socket printing)
    port: 9100                 # method: network — default JetDirect port

'cups' works on both Linux and macOS (both ship CUPS) and covers network
printers that are already set up as a CUPS queue. Use 'network' to print
directly to a printer's raw socket (port 9100) without any driver/queue
setup — most business/network printers support this.
"""

import platform
import socket
import subprocess


def run(config):
    return None


def _print_cups(path, printer):
    cmd = ['lp']
    if printer:
        cmd += ['-d', printer]
    cmd.append(path)
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def _print_windows(path, printer):
    import os
    if printer:
        # mswinpr2/win32print requires pywin32; shell out to avoid the extra dependency
        subprocess.run(
            ['powershell', '-Command', f'Get-Content -Path "{path}" | Out-Printer -Name "{printer}"'],
            check=True, capture_output=True, text=True,
        )
    else:
        os.startfile(path, 'print')


def _print_network_raw(path, host, port):
    with open(path, 'rb') as f:
        data = f.read()
    with socket.create_connection((host, port), timeout=10) as sock:
        sock.sendall(data)


def deliver(path, config):
    cfg = config.get('print', {})
    if not cfg:
        return

    method = cfg.get('method') or ('windows' if platform.system() == 'Windows' else 'cups')

    try:
        if method == 'cups':
            _print_cups(path, cfg.get('printer'))
        elif method == 'windows':
            _print_windows(path, cfg.get('printer'))
        elif method == 'network':
            host = cfg.get('host')
            if not host:
                print('  [print_plugin] method "network" requires a host')
                return
            _print_network_raw(path, host, int(cfg.get('port', 9100)))
        else:
            print(f'  [print_plugin] unknown method "{method}"')
            return
        print(f'  [print_plugin] sent to printer via {method}')
    except subprocess.CalledProcessError as e:
        print(f'  [print_plugin] print command failed: {e.stderr or e}')
    except Exception as e:
        print(f'  [print_plugin] print failed: {e}')
