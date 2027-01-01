# terraform-tart

Create local [Tart](https://tart.run/) VMs with Terraform and, optionally, make them resolvable via dnsmasq.

This project uses the [scottwinkler/shell provider](https://registry.terraform.io/providers/scottwinkler/shell) provider as an intermediary between Terraform and Tart.

## Requirements

- An Apple Silicon Mac with a supported macOS version
- Tart
- Terraform 1.7 or later
- Python 3
- dnsmasq, if DNS is enabled (the default)
- Access to a local or OCI image. Images can be large, and some registries require you to log in

## Get started

### 1. Configure your VMs

Copy the example and edit it to suit your Mac:

```sh
cp terraform.tfvars.example terraform.tfvars
```

The example creates two Linux VMs with a prefix of `dev` (`dev01` / `dev02`) + DNS records in the `tart.test` domain. Set `image` to a local Tart VM or an OCI image, then choose the CPU and memory settings you want. The image is responsible for guest setup and networking.

### 2. Set up DNS

To skip DNS, add `dns_enabled = false` to `terraform.tfvars` and skip to the next step.

Install dnsmasq:

```sh
brew install dnsmasq
```

Make sure this line is enabled in `/opt/homebrew/etc/dnsmasq.conf`:

```
conf-dir=/opt/homebrew/etc/dnsmasq.d/,*.conf
```

Instruct macOS to use dnsmasq for `tart.test`:

```sh
sudo mkdir -p /etc/resolver
echo "nameserver 127.0.0.1" | sudo tee /etc/resolver/tart.test
```

### 3. Create the VMs

```sh
terraform init
terraform plan
terraform apply
```

### 4. Connect

If DNS is enabled, restart dnsmasq to load the new records:

```sh
sudo brew services restart dnsmasq
ssh admin@dev01.tart.test
```

Without DNS, connect by IP address:

```sh
ssh admin@$(tart ip dev01)
```

These commands assume the image is configured with the default `admin` user.

## VM settings

Each VM defaults to 2 CPUs and 4096 MiB of memory. Set `disk` to a minimum size in decimal GB. Tart can grow the cloned disk, but it cannot shrink it. You may need to expand the guest partition separately.

For DNS records, the default domain is `tart.test`.

Changing the CPU, memory, or disk settings can stop and restart a VM. **Changing `image` destroys and replaces the VM and its disk.** Running `terraform destroy`, reducing a group's count, or removing a group also deletes the affected VMs and their data. Back up anything you want to keep. Terraform won't adopt an existing VM with the same name.

## DNS

The default domain is `tart.test`. To change it, update all of these:

- `dns_domain`
- each group's `domainname`
- the filename in `/etc/resolver/`

The default DNS setup works from the Mac only, not from inside the guests.

The dnsmasq provider writes a configuration file, but it doesn't restart dnsmasq or configure your host resolver. Your Terraform user needs write access to the configuration directory.

By default, the file is `/opt/homebrew/etc/dnsmasq.d/terraform-tart.conf`. Set `dnsmasq_config_file` if your installation uses a different path. After applying or destroying, validate the file if it exists and restart     dnsmasq (this is a limitation of dnsmasq, not of this project):

```sh
dnsmasq --test --conf-file=/opt/homebrew/etc/dnsmasq.d/terraform-tart.conf
sudo brew services restart dnsmasq
```

## Troubleshooting

- VM logs are in `~/.terraform-tart/logs/<name>.log`.
- If creation fails, the new VM is deleted automatically. If that cleanup also fails, run `tart stop <name>` and `tart delete <name>`.
- Check name resolution with `dscacheutil -q host -a name dev01.tart.test`. `dig` doesn't use `/etc/resolver` by default.
- To connect without DNS, run `ssh admin@$(tart ip dev01)`.
