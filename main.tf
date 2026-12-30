terraform {
  required_version = ">= 1.7"

  required_providers {
    shell = {
      source  = "scottwinkler/shell"
      version = "1.7.10"
    }
    dnsmasq = {
      source  = "elioetibr/dnsmasq"
      version = "0.0.3"
    }
  }
}

provider "shell" {}

provider "dnsmasq" {
  mode       = "local"
  config_dir = dirname(var.dnsmasq_config_file)
}
