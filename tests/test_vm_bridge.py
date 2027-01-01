import json
import os
import sys

import pytest

# Let Python find vm_bridge.py, which is one folder above this file.
this_folder = os.path.dirname(__file__)
project_folder = os.path.join(this_folder, "..")
sys.path.insert(0, project_folder)

import vm_bridge

# Our fake computer. These are emptied before every test.
vms = {}
commands_that_ran = []
errors = {}


def fake_tart(*args):
    commands_that_ran.append(list(args))
    action = args[0]

    # A test can ask for a command to fail.
    if action in errors:
        raise vm_bridge.BridgeError(errors[action])

    if action == "list":
        names = []
        for name in vms:
            names.append({"Name": name, "Running": vms[name]["Running"]})
        return json.dumps(names)
    if action == "get":
        return json.dumps(vms[args[1]])
    if action == "ip":
        return "192.168.64.5"
    if action == "clone":
        add_vm(args[2], running=False)
    if action == "stop":
        vms[args[1]]["Running"] = False
    if action == "delete":
        del vms[args[1]]
    return ""


def fake_start_vm(name):
    vms[name]["Running"] = True


def add_vm(name, running):
    vms[name] = {
        "CPU": 2,
        "Memory": 4096,
        "Disk": 50,
        "MACAddress": "aa:bb:cc:dd:ee:ff",
        "Running": running,
    }


# "autouse=True" means pytest runs this before every test, automatically.
@pytest.fixture(autouse=True)
def use_fake_tart(monkeypatch):
    vms.clear()
    commands_that_ran.clear()
    errors.clear()
    # "monkeypatch" swaps the real functions for ours, then puts them back.
    monkeypatch.setattr(vm_bridge, "command", fake_tart)
    monkeypatch.setattr(vm_bridge, "start_vm", fake_start_vm)


def test_reading_a_missing_vm_gives_nothing():
    result = vm_bridge.read("dev01")

    assert result is None


def test_reading_a_running_vm_shows_its_ip_without_waiting():
    add_vm("dev01", running=True)

    result = vm_bridge.read("dev01")

    assert result["status"] == "Running"
    assert result["ip"] == "192.168.64.5"
    assert ["ip", "dev01", "--wait", "0"] in commands_that_ran


def test_reading_a_stopped_vm_does_not_ask_for_an_ip():
    add_vm("dev01", running=False)

    result = vm_bridge.read("dev01")

    assert result["status"] == "Stopped"
    assert result["ip"] == ""


def test_reading_a_vm_that_has_no_ip_yet_still_works():
    add_vm("dev01", running=True)
    errors["ip"] = "no IP address found"

    result = vm_bridge.read("dev01")

    assert result["ip"] == ""


def test_reading_reports_other_ip_errors():
    add_vm("dev01", running=True)
    errors["ip"] = "something else broke"

    with pytest.raises(vm_bridge.BridgeError):
        vm_bridge.read("dev01")


def test_creating_a_vm_starts_it():
    result = vm_bridge.create("dev01", "my-image", 4, 8192, 60)

    assert result["status"] == "Running"
    assert result["ip"] == "192.168.64.5"
    assert [
        "set",
        "dev01",
        "--cpu",
        "4",
        "--memory",
        "8192",
        "--disk-size",
        "60",
    ] in commands_that_ran


def test_creating_never_touches_an_existing_vm():
    add_vm("dev01", running=True)

    with pytest.raises(vm_bridge.BridgeError):
        vm_bridge.create("dev01", "my-image", 4, 8192, None)

    assert "dev01" in vms


def test_a_failed_create_removes_the_new_vm():
    errors["set"] = "not enough memory"

    with pytest.raises(vm_bridge.BridgeError):
        vm_bridge.create("dev01", "my-image", 4, 8192, None)

    assert "dev01" not in vms


def test_updating_with_no_changes_does_not_restart():
    add_vm("dev01", running=True)

    vm_bridge.update("dev01", 2, 4096, 50)

    assert ["stop", "dev01"] not in commands_that_ran


def test_updating_the_cpu_count_restarts_the_vm():
    add_vm("dev01", running=True)

    result = vm_bridge.update("dev01", 4, 4096, 50)

    assert ["stop", "dev01"] in commands_that_ran
    assert result["status"] == "Running"


def test_the_disk_cannot_be_made_smaller():
    add_vm("dev01", running=True)

    with pytest.raises(vm_bridge.BridgeError):
        vm_bridge.update("dev01", 2, 4096, 20)

    # The VM must be left running.
    assert vms["dev01"]["Running"] is True


def test_updating_a_missing_vm_fails():
    with pytest.raises(vm_bridge.BridgeError):
        vm_bridge.update("dev01", 2, 4096, None)


def test_deleting_stops_and_removes_the_vm(monkeypatch):
    add_vm("dev01", running=True)
    # Pretend we typed: vm_bridge.py --action delete
    monkeypatch.setattr(sys, "argv", ["vm_bridge.py", "--action", "delete"])
    monkeypatch.setenv("VM_NAME", "dev01")

    vm_bridge.main()

    assert "dev01" not in vms
    assert ["stop", "dev01"] in commands_that_ran
