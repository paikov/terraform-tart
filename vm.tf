resource "shell_script" "vm" {
  for_each = local.vms

  lifecycle_commands {
    create = "python3 vm_bridge.py --action create"
    read   = "python3 vm_bridge.py --action read"
    update = "python3 vm_bridge.py --action update"
    delete = "python3 vm_bridge.py --action delete"
  }

  # A different image needs a new clone, including a new disk.
  triggers = {
    image = each.value.image
  }

  environment = {
    VM_NAME = each.value.name
    IMAGE   = each.value.image
    CPUS    = tostring(each.value.cpus)
    MEMORY  = tostring(each.value.memory)
    DISK    = each.value.disk == null ? "" : tostring(each.value.disk)
  }
}

# Read the live address separately: the resource's output can lag behind a refresh.
data "shell_script" "vm" {
  for_each = local.vms

  lifecycle_commands {
    read = "python3 vm_bridge.py --action read"
  }

  environment = {
    VM_NAME = each.key
  }

  depends_on = [shell_script.vm]
}
