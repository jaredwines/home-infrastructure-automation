# Home Infrastructure Automation

HIA is the intended home for reviewed infrastructure automation. The initial project contains only a connectivity test for Gateway, NAS and PVE. It is not yet deployed or verified against those systems.

## Boundaries

Follow the owning host's current support guidance and authorization before connecting or changing anything. PVE work is Jared-executed unless a scoped exception is authorized. Gateway and NAS are appliances: use their supported management paths and verify shell automation is appropriate. Preserve independent access, backups and recovery paths.

Keep credentials, private keys, vault passwords and other secrets outside this public repository. Host-side SSH aliases do not establish container access. Independently verify the container's target, account, credential and strict host-key trust before connecting. Do not disable host-key checking. Retain a way to recover HIA and run it from another authorized machine if Rotom is unavailable.

## Dependencies and validation

Install the exact `ansible-core` version from `requirements.txt` in an isolated Python environment supported by that release. It is a direct dependency pin, not a fully locked dependency tree. No external collections are required for the initial playbook. A container image and its dependency locking and update procedure remain to be selected and verified.

The inventory names real hosts, not an isolated test environment. Its aliases require separately verified SSH configuration; they are not configured by this repository. Validate without connecting:

```sh
ansible-inventory -i inventories/testing.yml --graph
ansible-playbook -i inventories/testing.yml playbooks/connectivity.yml --syntax-check
ansible-playbook -i inventories/testing.yml playbooks/connectivity.yml --list-hosts --limit ai-gateway
```

Only after explicit authorization and access verification, run against exactly one selected host, for example:

```sh
ansible-playbook -i inventories/testing.yml playbooks/connectivity.yml --limit ai-gateway
```

The playbook refuses to proceed unless an explicit limit resolves to one host. `ansible.builtin.ping` executes an Ansible module and may create remote temporary files; it is not ICMP or a zero-footprint check. The managed host must have a compatible Python interpreter. If it does not, stop and assess an approved alternative; do not install software merely to make this test pass. PVE execution remains Jared-executed except for a separately authorized scoped exception.
