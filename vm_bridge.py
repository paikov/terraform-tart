import argparse
import ipaddress
import json
import os
import subprocess
import sys
import time
from pathlib import Path


class BridgeError(Exception):
    pass


def command(*args):
    # Pass arguments directly so image names and VM names aren't interpreted by a shell.
    result = subprocess.run(
        ["tart", *args], check=False, capture_output=True, text=True
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise BridgeError(f"tart {args[0]} failed: {detail or result.returncode}")
    return result.stdout.strip()


def list_vms():
    result = json.loads(command("list", "--source", "local", "--format", "json"))
    if not isinstance(result, list):
        raise BridgeError("tart list returned an unexpected JSON value")
    return result


def find_vm(name):
    return next((vm for vm in list_vms() if vm.get("Name") == name), None)


def get_vm(name):
    data = json.loads(command("get", name, "--format", "json"))
    if not isinstance(data, dict):
        raise BridgeError("tart get returned an unexpected JSON value")
    for field in ("CPU", "Memory", "MACAddress", "Running"):
        if field not in data:
            raise BridgeError(f"tart get did not report {field}")
    if (
        not isinstance(data["Running"], bool)
        or type(data["CPU"]) is not int
        or type(data["Memory"]) is not int
        or not isinstance(data["MACAddress"], str)
        or not data["MACAddress"]
    ):
        raise BridgeError("tart get returned invalid VM configuration")
    return data


def get_ip(name, wait_seconds=120):
    address = command("ip", name, "--wait", str(wait_seconds))
    try:
        return str(ipaddress.IPv4Address(address))
    except ipaddress.AddressValueError as exc:
        raise BridgeError(
            f"tart ip returned an invalid IPv4 address: {address!r}"
        ) from exc


def start_vm(name):
    log_dir = Path.home() / ".terraform-tart" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{name}.log"
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            ["tart", "run", name, "--no-graphics"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    # Tart stays in the foreground while the VM runs, so check both its process
    # and its reported state rather than waiting for the command to exit.
    for _ in range(60):
        if process.poll() is not None:
            raise BridgeError(f"tart run exited early; see {log_path}")
        vm = find_vm(name)
        if vm and vm.get("Running") is True:
            return
        time.sleep(1)
    # Don't leave a half-started process behind, or it could block cleanup.
    process.kill()
    process.wait()
    raise BridgeError(f"Timed out starting {name}; see {log_path}")


def configure_vm(name, info, cpus, memory, disk):
    args = ["set", name, "--cpu", str(cpus), "--memory", str(memory)]
    current_disk = info.get("Disk")

    if disk is not None:
        if not isinstance(current_disk, (int, float)):
            raise BridgeError(
                "Cannot determine stopped VM disk size; refusing to resize"
            )
        if disk < current_disk:
            raise BridgeError(
                f"Cannot shrink {name}'s disk from {current_disk} GB to {disk} GB"
            )
        if disk > current_disk:
            args.extend(["--disk-size", str(disk)])
    command(*args)


def state(name, info, ip):
    disk = info.get("Disk")
    return {
        "name": name,
        "status": "Running" if info["Running"] else "Stopped",
        "ip": ip,
        "cpus": str(info["CPU"]),
        "memory": str(info["Memory"]),
        "disk": "" if disk is None else str(disk),
        "mac_address": str(info["MACAddress"]),
    }


def read(name):
    if find_vm(name) is None:
        return None
    info = get_vm(name)
    ip = ""
    if info["Running"]:
        try:
            ip = get_ip(name, wait_seconds=0)
        except BridgeError as exc:
            if "no IP address found" not in str(exc):
                raise
            print(
                f"{exc}; DNS may remain stale until a successful apply",
                file=sys.stderr,
            )
    return state(name, info, ip)


def stop_vm(name):
    vm = find_vm(name)
    if vm and vm.get("Running"):
        command("stop", name)


def remove_failed_vm(name):
    # Best effort: report cleanup problems without hiding the original error.
    try:
        stop_vm(name)
    except (BridgeError, OSError, ValueError) as exc:
        print(f"Stopping {name} during cleanup failed: {exc}", file=sys.stderr)
    try:
        command("delete", name)
    except (BridgeError, OSError) as exc:
        print(
            f"Cleanup of {name} failed: {exc}; inspect it manually",
            file=sys.stderr,
        )


def create(name, image, cpus, memory, disk):
    if find_vm(name):
        raise BridgeError(f"VM {name} already exists; refusing to adopt or delete it")
    command("clone", image, name)

    # This run created the clone, so it holds no user data. Remove it on any
    # failure, so that the next apply can start cleanly.
    try:
        configure_vm(name, get_vm(name), cpus, memory, disk)
        start_vm(name)
        info = get_vm(name)
        return state(name, info, get_ip(name))
    except (BridgeError, OSError, ValueError):
        remove_failed_vm(name)
        raise


def update(name, cpus, memory, disk):
    if find_vm(name) is None:
        raise BridgeError(
            f"VM {name} does not exist; refresh Terraform state before retrying"
        )
    info = get_vm(name)
    current_disk = info.get("Disk")
    if (
        disk is not None
        and isinstance(current_disk, (int, float))
        and disk < current_disk
    ):
        raise BridgeError(
            f"Cannot shrink {name}'s disk from {info['Disk']} GB to {disk} GB"
        )
    disk_matches = disk is None or current_disk == disk
    config_matches = info["CPU"] == cpus and info["Memory"] == memory and disk_matches
    if info["Running"] and not config_matches:
        stop_vm(name)
        info = get_vm(name)
    if not info["Running"]:
        configure_vm(name, info, cpus, memory, disk)
        start_vm(name)
        info = get_vm(name)
    return state(name, info, get_ip(name))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--action",
        required=True,
        choices=("create", "read", "update", "delete"),
    )
    args = parser.parse_args()
    name = os.environ["VM_NAME"]

    if args.action == "delete":
        if find_vm(name):
            stop_vm(name)
            command("delete", name)
        return

    if args.action == "read":
        result = read(name)
    else:
        cpus = int(os.environ["CPUS"])
        memory = int(os.environ["MEMORY"])
        disk = int(os.environ["DISK"]) if os.environ["DISK"] else None
        if args.action == "create":
            result = create(name, os.environ["IMAGE"], cpus, memory, disk)
        else:
            result = update(name, cpus, memory, disk)
    # No output tells the shell provider that a VM found during refresh is gone.
    if result is not None:
        print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (BridgeError, OSError, ValueError, KeyError) as exc:
        print(f"terraform-tart: {exc}", file=sys.stderr)
        sys.exit(1)
