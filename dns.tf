resource "dnsmasq_config" "dns" {
  count    = var.dns_enabled ? 1 : 0
  filename = basename(var.dnsmasq_config_file)

  global {
    domain       = var.dns_domain
    expand_hosts = true
  }
  custom_options = [
    "listen-address=${var.dns_listen_address}",
    "local=/${var.dns_domain}/",
  ]

  dynamic "host_record" {
    for_each = {
      for name, record in local.dns_records : name => record
      if record.ip != ""
    }
    content {
      name = host_record.value.name
      ipv4 = host_record.value.ip
    }
  }
}
