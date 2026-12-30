locals {
  vms = merge([
    for group_name, group in var.vm_groups : {
      for index in range(group.count) :
      format("%s%02d", group_name, index + group.starting_index) => {
        name       = format("%s%02d", group_name, index + group.starting_index)
        image      = group.image
        cpus       = group.cpus
        memory     = group.memory
        disk       = group.disk
        domainname = group.domainname
      }
    }
  ]...)

  dns_records = {
    for name, vm in data.shell_script.vm : name => {
      name = "${vm.output.name}.${local.vms[name].domainname}"
      ip   = vm.output.ip
    }
  }
}
