output "vm_status" {
  description = "Each VM's settings, status, address, and DNS name."
  value = {
    for name, vm in data.shell_script.vm : name => {
      name        = vm.output.name
      fqdn        = "${vm.output.name}.${local.vms[name].domainname}"
      status      = vm.output.status
      ip          = vm.output.ip
      cpus        = vm.output.cpus
      memory      = vm.output.memory
      disk        = vm.output.disk
      mac_address = vm.output.mac_address
    }
  }
}

output "dnsmasq_config" {
  description = "The dnsmasq configuration path and VM records, or null if DNS is disabled."
  value = var.dns_enabled ? {
    path    = dnsmasq_config.dns[0].output_path
    records = local.dns_records
  } : null
}
