variable "vm_groups" {
  description = "Groups of VMs with the same settings. Memory is in MiB; disk is in decimal GB."
  type = map(object({
    count          = optional(number, 1)
    starting_index = optional(number, 1)
    image          = string
    cpus           = optional(number, 2)
    memory         = optional(number, 4096)
    disk           = optional(number)
    domainname     = optional(string, "tart.test")
  }))

  validation {
    condition = alltrue([
      for name, group in var.vm_groups :
      can(regex("^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", name)) &&
      length(name) <= 57 &&
      group.count >= 0 && group.count <= 1000 && floor(group.count) == group.count &&
      group.starting_index >= 0 && floor(group.starting_index) == group.starting_index &&
      length(format("%s%02d", name, group.starting_index + max(group.count - 1, 0))) <= 63 &&
      length(format("%s%02d", name, group.starting_index + max(group.count - 1, 0))) + 1 + length(group.domainname) <= 253 &&
      group.cpus >= 1 && group.cpus <= 65535 && floor(group.cpus) == group.cpus &&
      group.memory >= 1 && floor(group.memory) == group.memory &&
      (group.disk == null ? true : group.disk >= 1 && group.disk <= 65535 && floor(group.disk) == group.disk) &&
      length(trimspace(group.image)) > 0 &&
      length(group.domainname) <= 253 &&
      alltrue([for label in split(".", group.domainname) :
        length(label) <= 63 && can(regex("^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", label))
      ])
    ])
    error_message = "Use lowercase DNS names for groups and domains, valid integer resource settings, and a nonempty image."
  }

  validation {
    condition = length(distinct(flatten([
      for name, group in var.vm_groups : [
        for index in range(group.count) : format("%s%02d", name, group.starting_index + index)
      ]
    ]))) == sum(concat([for group in values(var.vm_groups) : group.count], [0]))
    error_message = "VM groups must not generate duplicate names."
  }
}

variable "dns_enabled" {
  description = "Whether to manage dnsmasq records for VMs with an IP address."
  type        = bool
  default     = true
  nullable    = false
}

variable "dnsmasq_config_file" {
  description = "Path to a writable configuration file that dnsmasq will load."
  type        = string
  default     = "/opt/homebrew/etc/dnsmasq.d/terraform-tart.conf"
}

variable "dns_domain" {
  description = "Local domain to configure in dnsmasq."
  type        = string
  default     = "tart.test"

  validation {
    condition = length(var.dns_domain) <= 253 && alltrue([
      for label in split(".", var.dns_domain) :
      length(label) <= 63 && can(regex("^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", label))
    ])
    error_message = "dns_domain must be a lowercase DNS name."
  }
}

variable "dns_listen_address" {
  description = "Address on which dnsmasq should listen."
  type        = string
  default     = "127.0.0.1"

  validation {
    condition     = can(regex("^[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+$", var.dns_listen_address)) && can(cidrhost("${var.dns_listen_address}/32", 0))
    error_message = "dns_listen_address must be an IPv4 address."
  }
}
