# Terraform Tart

Create local [Tart](https://tart.run/) VMs with Terraform and, optionally, make them resolvable via dnsmasq.

Terraform uses the [scottwinkler/shell provider](https://registry.terraform.io/providers/scottwinkler/shell) to run the scripts that manage Tart VMs.

## Requirements

- An Apple Silicon Mac with a supported macOS version and Tart installed.
- Terraform 1.7 or later.
- Python 3.
- dnsmasq, if DNS is enabled (the default).
- Access to a local or OCI image. Images can be large, and some registries require you to log in.

## Get started

Copy the example and edit it to suit your Mac:

```sh
cp terraform.tfvars.example terraform.tfvars
```

The example creates two Linux VMs with a prefix of `dev` (`dev01` / `dev02`) + DNS records in the `tart.test` domain. Set `image` to a local Tart VM or an OCI image, then choose the CPU and memory settings you want. The image is responsible for guest setup and networking.

```sh
terraform init
terraform plan
terraform apply

# SSH into one of the resulting VMs, assuming the default `admin` user
ssh admin@dev01.tart.test
```

## VM settings

Each VM defaults to 2 CPUs and 4096 MiB of memory. Set `disk` to a minimum size in decimal GB. Tart can grow the cloned disk, but it cannot shrink it. You may need to expand the guest partition separately.

For DNS records, the default domain is `tart.test`.

Changing the CPU, memory, or disk settings can stop and restart a VM. **Changing `image` destroys and replaces the VM and its disk.** Running `terraform destroy`, reducing a group's count, or removing a group also deletes the affected VMs and their data. Back up anything you want to keep. Terraform won't adopt an existing VM with the same name.

## DNS

The dnsmasq provider writes a configuration file, but it doesn't restart dnsmasq or configure your host resolver. Make sure dnsmasq loads the directory, your Terraform user can write to it, and your DNS clients query this dnsmasq instance.

By default, the file is `/opt/homebrew/etc/dnsmasq.d/terraform-tart.conf`. Set `dnsmasq_config_file` if your installation uses a different path. After applying or destroying, validate the file when it exists and restart dnsmasq (this is a limitation of dnsmasq, not of this project). For example, with Homebrew:

```sh
dnsmasq --test --conf-file=/opt/homebrew/etc/dnsmasq.d/terraform-tart.conf"
sudo brew services restart dnsmasq
```
