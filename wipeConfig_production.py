#!/usr/bin/env python3
"""
PRODUCTION Config Wiper - Combines all successful methods
- Extended timeouts for slow switches
- Confirmation prompt handling
- Multiple syntax attempts
- Full config parsing fallback
- Comprehensive error handling
"""

from nornir import InitNornir
from nornir.core.task import Task, Result
import pandas as pd
import os
import time
import re
from dotenv import load_dotenv
from getpass import getpass
from datetime import datetime
import yaml

def setup_environment():
    """Load environment variables and credentials"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(script_dir, '.env')
    load_dotenv(env_path)
    
    # Get credentials
    username = os.getenv('DEVICE_USERNAME') or os.getenv('USERNAME') or input("Username: ")
    password = os.getenv('DEVICE_PASSWORD') or os.getenv('PASSWORD') or getpass("Password: ")
    enable_secret = os.getenv('DEVICE_ENABLE_SECRET') or os.getenv('ENABLE_SECRET') or getpass("Enable password: ")
    
    # Get target usernames (from env or interactive input; no hardcoded defaults)
    target_usernames_env = (os.getenv('TARGET_USERNAMES') or '').strip()
    if target_usernames_env:
        target_usernames = [name.strip() for name in target_usernames_env.split(',') if name.strip()]
    else:
        entered = input("Target usernames to remove (comma-separated, leave blank for none): ").strip()
        target_usernames = [name.strip() for name in entered.split(',') if name.strip()] if entered else []
    
    return username, password, enable_secret, target_usernames, script_dir

def create_nornir_inventory(script_dir, switch_ips, username, password, enable_secret):
    """Create Nornir inventory with EXTENDED timeouts for all switches"""
    
    try:
        # Create inventory directory
        inventory_dir = os.path.join(script_dir, "inventory")
        os.makedirs(inventory_dir, exist_ok=True)
        
        # Create hosts.yaml
        hosts_data = {}
        for ip in switch_ips:
            host_name = f"switch_{ip.replace('.', '_')}"
            hosts_data[host_name] = {
                "hostname": ip,
                "groups": ["cisco_switches"],
                "data": {
                    "device_ip": ip
                }
            }
        
        hosts_file = os.path.join(inventory_dir, "hosts.yaml")
        with open(hosts_file, 'w') as f:
            yaml.dump(hosts_data, f, default_flow_style=False)
        
        # Create groups.yaml with PRODUCTION settings (extended timeouts)
        groups_data = {
            "cisco_switches": {
                "platform": "cisco_ios",
                "username": username,
                "password": password,
                "connection_options": {
                    "netmiko": {
                        "extras": {
                            "secret": enable_secret,
                            "fast_cli": False,
                            "timeout": 300,  # 5 minutes for slow switches
                            "read_timeout_override": 300,  # 5 minutes
                            "global_delay_factor": 4,  # 4x slower for reliability
                            "conn_timeout": 120  # 2 minutes to connect
                        }
                    }
                }
            }
        }
        
        groups_file = os.path.join(inventory_dir, "groups.yaml")
        with open(groups_file, 'w') as f:
            yaml.dump(groups_data, f, default_flow_style=False)
        
        # Create defaults.yaml
        defaults_data = {
            "inventory": {
                "plugin": "SimpleInventory",
                "options": {
                    "host_file": hosts_file.replace("\\", "/"),
                    "group_file": groups_file.replace("\\", "/")
                }
            },
            "runner": {
                "plugin": "threaded",
                "options": {
                    "num_workers": 50  # Reduced for stability with slow switches
                }
            }
        }
        
        defaults_file = os.path.join(script_dir, "config.yaml")
        with open(defaults_file, 'w') as f:
            yaml.dump(defaults_data, f, default_flow_style=False)
        
        return inventory_dir
        
    except Exception as e:
        print(f"❌ Error creating inventory files: {e}")
        raise

def reliable_send_command(connection, command, device_ip, use_include=True):
    """Reliable command sending with fallback methods"""
    
    print(f"🔄 [{device_ip}] Executing: {command}")
    
    try:
        # First attempt: Regular approach with extended timeout
        output = connection.send_command(command, delay_factor=8, read_timeout=300)
        
        # Minimal filtering - only remove prompts
        clean_lines = []
        for line in output.splitlines():
            stripped = line.strip()
            if stripped and not stripped.endswith('#') and not stripped.endswith('>'):
                clean_lines.append(stripped)
        
        clean_output = "\n".join(clean_lines)
        
        if clean_output or not use_include:
            print(f"✅ [{device_ip}] Got response ({len(clean_output)} chars)")
            return clean_output
        else:
            print(f"ℹ️ [{device_ip}] Empty response - command may have failed")
            return ""
            
    except Exception as e:
        print(f"❌ [{device_ip}] Command failed: {e}")
        return ""

def extract_banner_motd_fixed(full_config):
    """FIXED: Extract banner motd with proper delimiter handling"""
    banner_lines = []
    in_banner = False
    delimiter = None
    
    for line in full_config.splitlines():
        stripped_line = line.strip()
        
        if stripped_line.startswith("banner motd "):
            in_banner = True
            banner_part = stripped_line[len("banner motd "):].strip()
            if banner_part:
                delimiter = banner_part[0]
                banner_lines.append(stripped_line)
                if len(banner_part) > 1 and banner_part.endswith(delimiter):
                    in_banner = False
                    break
        elif in_banner:
            banner_lines.append(line.rstrip())
            # FIXED: Stop at delimiter line
            if delimiter and stripped_line == delimiter:
                in_banner = False
                break
    
    return banner_lines

def parse_line_configurations(full_config):
    """Parse line configurations for password 7s and login local"""
    line_configs = {}
    lines = full_config.splitlines()
    in_line_section = False
    current_line = None
    
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("line "):
            in_line_section = True
            current_line = stripped
            line_configs[current_line] = []
        elif in_line_section and stripped == "!":
            in_line_section = False
            current_line = None
        elif in_line_section and current_line and stripped:
            line_configs[current_line].append(stripped)
    
    return line_configs

def remove_username_with_confirmation(connection, username, device_ip):
    """Remove username handling confirmation prompt"""
    
    print(f"📝 [{device_ip}] Removing username {username} (with confirmation handling)...")
    
    try:
        cmd = f"no username {username}"
        output = connection.send_command_timing(cmd, delay_factor=8, read_timeout=60)
        
        # Check if confirmation is requested
        if "confirm" in output.lower() or "[confirm]" in output:
            print(f"    🔔 Confirmation prompt detected, sending confirmation")
            confirm_output = connection.send_command_timing("y", delay_factor=8, read_timeout=60)
            print(f"    ✅ Username {username} removed with confirmation")
            return True
        else:
            print(f"    ✅ Username {username} removed")
            return True
            
    except Exception as e:
        print(f"    ❌ Failed to remove username {username}: {e}")
        return False

def remove_ip_domain_robust(connection, domain_name, device_ip):
    """Remove IP domain-name with multiple syntax attempts"""
    
    print(f"📝 [{device_ip}] Removing IP domain-name {domain_name}...")
    
    # Try different syntax approaches
    removal_attempts = [
        f"no ip domain-name {domain_name}",
        f"no ip domain-name",
        f"no ip domain name {domain_name}",
    ]
    
    for i, cmd in enumerate(removal_attempts, 1):
        try:
            output = connection.send_command_timing(cmd, delay_factor=8, read_timeout=60)
            
            # Check for error indicators
            if any(error in output.lower() for error in ['invalid', 'error', 'failed']):
                if i < len(removal_attempts):
                    continue  # Try next syntax
                else:
                    print(f"    ❌ All syntax attempts failed")
                    return False
            else:
                print(f"    ✅ Removed with syntax attempt {i}")
                return True
                
        except Exception as e:
            if i < len(removal_attempts):
                continue
            else:
                print(f"    ❌ All attempts failed: {e}")
                return False
    
    return False

def apply_config_changes_robust(connection, removal_cmds, line_fixes, device_ip):
    """Apply configuration changes with robust error handling"""
    
    try:
        print(f"🚀 [{device_ip}] Applying {len(removal_cmds) + len(line_fixes)} changes...")
        
        # Enter config mode
        connection.send_command_timing("configure terminal", delay_factor=8, read_timeout=60)
        time.sleep(3)
        
        successful_changes = 0
        total_changes = len(removal_cmds) + len(line_fixes)
        
        # Apply standard removal commands
        for i, cmd in enumerate(removal_cmds, 1):
            try:
                # Special handling for specific command types
                if cmd.startswith("no username "):
                    username = cmd.split()[2]
                    if remove_username_with_confirmation(connection, username, device_ip):
                        successful_changes += 1
                elif cmd.startswith("no ip domain-name "):
                    domain = cmd[len("no ip domain-name "):].strip()
                    if remove_ip_domain_robust(connection, domain, device_ip):
                        successful_changes += 1
                else:
                    # Standard command
                    connection.send_command_timing(cmd, delay_factor=8, read_timeout=60)
                    print(f"    ✅ Applied: {cmd}")
                    successful_changes += 1
                
                time.sleep(2)  # Pause between commands
                
            except Exception as e:
                print(f"    ❌ Failed: {cmd} - {e}")
        
        # Apply line fixes
        for line_name, fixes in line_fixes.items():
            try:
                connection.send_command_timing(line_name, delay_factor=8, read_timeout=60)
                time.sleep(2)
                
                for fix in fixes:
                    connection.send_command_timing(fix, delay_factor=8, read_timeout=60)
                    time.sleep(1)
                
                connection.send_command_timing("exit", delay_factor=8, read_timeout=60)
                print(f"    ✅ Applied line fixes to: {line_name}")
                successful_changes += 1
                time.sleep(2)
                
            except Exception as e:
                print(f"    ❌ Line fix failed: {line_name} - {e}")
        
        # Exit config mode and save
        connection.send_command_timing("end", delay_factor=8, read_timeout=60)
        time.sleep(3)
        connection.send_command_timing("write memory", delay_factor=10, read_timeout=120)
        
        print(f"🎉 [{device_ip}] Successfully applied {successful_changes}/{total_changes} changes!")
        return successful_changes
        
    except Exception as e:
        print(f"❌ [{device_ip}] Failed to apply changes: {e}")
        return 0

def wipe_device_config_production(task: Task, target_usernames: list):
    """PRODUCTION task with all successful methods combined"""
    device_ip = task.host.data.get("device_ip", task.host.hostname)
    target_usernames_lower = {u.lower() for u in target_usernames}
    
    print(f"🔌 [{device_ip}] Starting PRODUCTION cleanup...")
    print(f"🎯 [{device_ip}] Target usernames: {target_usernames}")
    
    try:
        # Get direct netmiko connection
        connection = task.host.get_connection("netmiko", task.nornir.config)
        
        # Ensure we're in enable mode
        print(f"🔐 [{device_ip}] Ensuring enable mode...")
        if "#" not in connection.find_prompt():
            connection.enable()
        
        # Setup terminal
        connection.send_command("terminal length 0", delay_factor=5)
        connection.send_command("terminal width 511", delay_factor=5)
        time.sleep(2)
        
        # Get full configuration (works reliably on all switches)
        print(f"📄 [{device_ip}] Getting full configuration...")
        full_config = connection.send_command("show running-config", delay_factor=10, read_timeout=300)
        print(f"📊 [{device_ip}] Got {len(full_config)} characters of config")
        
        # Initialize removal commands and line fixes
        removal_cmds = []
        line_fixes = {}
        
        # Parse all configurations from full config (most reliable method)
        print(f"🔍 [{device_ip}] Parsing configurations...")
        
        for line in full_config.splitlines():
            stripped = line.strip()
            
            # 1. Target usernames
            if stripped.startswith("username "):
                parts = stripped.split()
                if len(parts) >= 2:
                    user_name = parts[1]
                    if user_name.lower() in target_usernames_lower:
                        removal_cmds.append(f"no username {user_name}")
                        print(f"✅ [{device_ip}] Will remove username: {user_name}")
                    else:
                        print(f"🛡️ [{device_ip}] Protecting username: {user_name}")
            
            # 2. TACACS configurations
            elif stripped.startswith("tacacs-server"):
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove TACACS: {stripped}")
            
            # 3. IP configurations
            elif stripped.startswith("ip domain-name "):
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove IP domain: {stripped}")
            elif stripped.startswith("ip host "):
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove IP host: {stripped}")
            elif stripped.startswith("ip name-server "):
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove IP name-server: {stripped}")
            
            # 4. NTP servers
            elif stripped.startswith("ntp server"):
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove NTP: {stripped}")
            
            # 5. Logging configurations
            elif "logging" in stripped and "10.6.4.20" in stripped:
                removal_cmds.append(f"no {stripped}")
                print(f"✅ [{device_ip}] Will remove logging: {stripped}")
        
        # 6. Banner MOTD (requires special parsing)
        print(f"📢 [{device_ip}] Processing banner motd...")
        banner_motd_lines = extract_banner_motd_fixed(full_config)
        if banner_motd_lines:
            removal_cmds.append("no banner motd")
            print(f"✅ [{device_ip}] Will remove banner motd ({len(banner_motd_lines)} lines)")
        
        # 7. SNMP configurations (remove ALL if any exist)
        if "snmp-server" in full_config:
            removal_cmds.append("no snmp-server")
            print(f"✅ [{device_ip}] Will remove ALL SNMP configurations")
        
        # 8. Line configurations (password 7 removal and login local)
        print(f"📞 [{device_ip}] Processing line configurations...")
        line_configs = parse_line_configurations(full_config)
        
        for line_name, configs in line_configs.items():
            has_password7 = any("password 7" in config for config in configs)
            has_login_local = any("login local" in config for config in configs)
            
            if has_password7 or not has_login_local:
                line_fixes[line_name] = []
                if has_password7:
                    line_fixes[line_name].append("no password 7")
                    print(f"✅ [{device_ip}] Will remove password 7 from: {line_name}")
                if not has_login_local:
                    line_fixes[line_name].append("login local")
                    print(f"✅ [{device_ip}] Will add login local to: {line_name}")
        
        # Apply all changes
        total_changes = len(removal_cmds) + len(line_fixes)
        if total_changes > 0:
            print(f"🔧 [{device_ip}] Found {total_changes} configurations to modify")
            
            successful = apply_config_changes_robust(connection, removal_cmds, line_fixes, device_ip)
            
            return Result(
                host=task.host,
                result={
                    "status": "success",
                    "changes_applied": successful,
                    "total_planned": total_changes,
                    "removal_commands": len(removal_cmds),
                    "line_fixes": len(line_fixes)
                }
            )
        else:
            print(f"ℹ️ [{device_ip}] No configurations found to remove")
            return Result(host=task.host, result={"status": "no_changes"})
            
    except Exception as e:
        print(f"❌ [{device_ip}] Task failed: {e}")
        return Result(host=task.host, result=f"Task failed: {str(e)}", failed=True)

def main():
    """Main execution function"""
    print("🚀 Starting PRODUCTION Config Wiper")
    print("🔧 Combines all successful methods:")
    print("   ⏰ Extended timeouts for slow switches")
    print("   🔔 Confirmation prompt handling")
    print("   🎯 Multiple syntax attempts")
    print("   📄 Full config parsing (most reliable)")
    print("   🛡️  Robust error handling")
    
    # Setup environment
    username, password, enable_secret, target_usernames, script_dir = setup_environment()
    
    # Load switch IPs
    excel_path = os.path.join(script_dir, "switch_list.xlsx")
    try:
        df = pd.read_excel(excel_path)
        switch_ips = df['IP'].dropna().tolist()
        print(f"📋 Loaded {len(switch_ips)} switches")
    except Exception as e:
        print(f"❌ Failed to load switch list: {e}")
        return
    
    # Create Nornir inventory
    create_nornir_inventory(script_dir, switch_ips, username, password, enable_secret)
    
    # Initialize Nornir
    config_file = os.path.join(script_dir, "config.yaml")
    nr = InitNornir(config_file=config_file)
    
    print(f"🎯 Target usernames to remove: {', '.join(target_usernames) if target_usernames else 'none'}")
    print(f"🛡️ PROTECTED: primeadmin (and any others not in target list)")
    print(f"📡 Processing {len(switch_ips)} devices with PRODUCTION method...")
    
    # Execute
    start_time = datetime.now()
    result = nr.run(task=wipe_device_config_production, target_usernames=target_usernames)
    end_time = datetime.now()
    
    # Results summary
    execution_time = (end_time - start_time).total_seconds()
    successful = len([host for host, result in result.items() if not result.failed])
    failed = len([host for host, result in result.items() if result.failed])
    
    print(f"\n📊 Execution completed in {execution_time:.2f} seconds")
    print(f"✅ Successful: {successful}")
    print(f"❌ Failed: {failed}")
    
    # Detailed summary
    total_changes = 0
    for host, host_result in result.items():
        if not host_result.failed and isinstance(host_result.result, dict):
            total_changes += host_result.result.get("changes_applied", 0)
    
    print(f"\n🎉 Final Summary:")
    print(f"   📝 Total changes applied: {total_changes}")
    print(f"   🔑 Removed: usernames, TACACS, IP configs, banner motd, NTP, logging, SNMP, password 7s")
    print(f"   🛡️ Added: login local where missing")

if __name__ == "__main__":
    main() 