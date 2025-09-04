# Config Wiper

This tool removes specific configurations from Cisco switches, including user accounts, SNMP settings, NTP configurations, logging hosts, and other specified configuration elements. It's designed for cleaning up switch configurations during decommissioning or security hardening.

**✅ Latest Version**: Fixed parallel processing with automatic enable mode handling for all Cisco devices.

## Features

- **🚀 Fast Parallel Processing**: Handles multiple switches simultaneously
- **🔐 Automatic Enable Mode**: Ensures privileged access for all configuration operations  
- **🛡️ Smart User Protection**: Removes target users while protecting critical accounts like `primeadmin`
- **📋 Comprehensive Cleanup**: Removes usernames, TACACS, logging, SNMP, DNS, and line configurations
- **🔧 Robust Error Handling**: Works with devices that have buffering/caching issues
- **📊 Detailed Reporting**: Provides comprehensive execution summaries

## Purpose

- **Remove user accounts** for a configurable list of target usernames (set via `TARGET_USERNAMES`)
- **Clean TACACS configurations** for security purposes
- **Remove logging hosts** (e.g., `logging 10.6.4.20`)
- **Clear SNMP engineID configurations**
- **Clean DNS and domain settings** (`ip domain-name`, `ip host`, `ip name-server`)
- **Fix line configurations**: Remove `password 7` and ensure `login local`

## Prerequisites

- Python 3.7 or higher
- Network access to target Cisco switches
- Administrative credentials with enable access
- Excel file with switch IP addresses

## Installation

Install required dependencies:
```bash
pip install -r requirements.txt
```

## Configuration

### Environment Variables (Recommended)

For automated execution or security, use environment variables:

1. Copy the example environment file:
   ```bash
   cp env.example .env
   ```

2. Edit `.env` with your credentials and targets:
   ```bash
   # Network device credentials
   DEVICE_USERNAME=your_network_username
   DEVICE_PASSWORD=your_network_password
   DEVICE_ENABLE_SECRET=your_enable_password
   
   # Target usernames to remove (comma-separated). Example:
   # TARGET_USERNAMES=admin1,admin2,opsuser
   # Leave unset or empty to remove none
   TARGET_USERNAMES=
   ```

⚠️ **Security Note**: Never commit the `.env` file to version control.

### Excel File Format

The script requires an Excel file named `switch_list.xlsx` with:
- A column named **"IP"** containing switch IP addresses
- Each row should contain one IP address

Example:
| IP            |
|---------------|
| 192.168.1.10  |
| 192.168.1.11  |
| 192.168.1.12  |

## Target Configurations

The script removes the following configurations:

### User Accounts (Configurable)
- Defined via `TARGET_USERNAMES` in `.env` (comma-separated)
- ✅ **Protected**: `primeadmin` and other non-target users

### Configuration Elements
- **TACACS servers** (`tacacs-server` commands)
- **Logging hosts** (`logging 10.6.4.20` and similar)
- **SNMP engineID** (specific local engineID: `8000000903000021A0DEEE30`)
- **Domain settings** (`ip domain-name`, `ip domain name`, `ip host`, `ip name-server`)
- **Line configurations**: Removes `password 7` and adds `login local`

## Usage

### Using Environment Variables (Recommended)

1. Place your `switch_list.xlsx` file in the same directory as the script
2. Configure your `.env` file with credentials
3. Run the script:
   ```bash
   python wipeConfig.py
   ```

### Interactive Mode

1. Place your `switch_list.xlsx` file in the same directory as the script
2. Run the script and enter credentials when prompted:
   ```bash
   python wipeConfig.py
   ```
3. The script will prompt for:
   - Username
   - Password  
   - Enable password

## Recent Fixes & Improvements

### ✅ Enable Mode Fix (Latest)
- **Fixed**: Automatic enable mode entry for all devices
- **Result**: Script now properly accesses privileged commands on all Cisco devices
- **Impact**: Resolves "Invalid input detected" errors and missing configurations

### ✅ Parallel Processing
- **Enhanced**: Optimized for 100+ concurrent device connections
- **Improved**: Cache clearing for devices with buffering issues
- **Added**: Comprehensive error handling and retries

### ✅ Configuration Detection
- **Fixed**: Proper parsing of all configuration types
- **Enhanced**: Support for alternate syntax (e.g., `ip domain name` vs `ip domain-name`)
- **Improved**: Local parsing fallback for problematic devices

## Execution Example

```
🚀 Starting Ultimate Fixed Parallel Config Wiper
🔧 Optimized for problematic devices with buffering issues
📋 Loaded 156 switches
🎯 Target usernames to remove: admin1, admin2, opsuser
🛡️ PROTECTED: primeadmin (and any others not in target list)
📡 Processing 156 devices with ultimate fixed method...

🔌 [10.170.237.11] Starting ultimate fixed cleanup...
🔐 [10.170.237.11] Ensuring enable mode...
🔍 [10.170.237.11] Privilege level: Current privilege level is 15
🔧 [10.170.237.11] Setting up terminal...
👤 [10.170.237.11] Getting usernames...
✅ [10.170.237.11] Will remove username: netadmin
🛡️ [10.170.237.11] Protecting username: primeadmin
🔧 [10.170.237.11] Applying 3 changes...
🎉 [10.170.237.11] Successfully applied 3 changes!

📊 Execution completed in 45.2 seconds
✅ Successful: 154
❌ Failed: 2
🎉 Final Summary:
   👤 Usernames removed: 89
   🔧 Other configs removed: 234
   📞 Line fixes applied: 178
```

## Protected Accounts

The following accounts are **NEVER** removed:
- **primeadmin** (explicitly protected)
- Any username not in the target list

## Error Handling

The script includes robust error handling for:
- **Connection timeouts** with automatic retries
- **Device buffering issues** with cache clearing
- **Command failures** with alternative approaches
- **Privilege access problems** with automatic enable mode

## Logging

- **Console output**: Real-time progress and results
- **Detailed logging**: All operations logged for audit purposes
- **Error tracking**: Failed operations clearly identified

## Security Considerations

- **Credential Protection**: Use `.env` files instead of hardcoded credentials
- **Enable Access Required**: Script requires privileged access to modify configurations
- **Backup Recommended**: Always backup configurations before running cleanup operations
- **Test First**: Run on a small subset before large deployments

## Troubleshooting

### Common Issues

1. **"Invalid input detected" errors**
   - ✅ **Fixed**: Enable mode now automatically enabled
   - **Cause**: Script wasn't in privileged mode

2. **Empty configuration detection**
   - ✅ **Fixed**: Improved parsing and enable mode access
   - **Fallback**: Local parsing if device-side filtering fails

3. **Connection timeouts**
   - **Solution**: Script includes automatic retries with exponential backoff
   - **Configure**: Increase timeouts in inventory/groups.yaml if needed

### Getting Help

If you encounter issues:
1. Check that your credentials have enable access
2. Verify the Excel file format matches requirements
3. Test with a single device first
4. Check the console output for specific error messages

## File Structure

```
wiping config/
├── wipeConfig.py              # Main script (fixed parallel version)
├── wipeConfig_old.py          # Backup of original script
├── README.md                  # This documentation
├── requirements.txt           # Python dependencies
├── env.example               # Environment variable template
├── switch_list.xlsx          # Your switch IP list (create this)
├── inventory/                # Auto-generated Nornir inventory
│   ├── hosts.yaml
│   └── groups.yaml
└── config.yaml               # Auto-generated Nornir configuration
``` 