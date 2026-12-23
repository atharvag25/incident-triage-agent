# Terraform Infrastructure

## Structure

- environments/dev: development environment root module
- modules: reusable infrastructure modules

## Remote State Design

Terraform state will eventually use an Azure Storage Account
with the AzureRM backend.

Planned configuration:

- Backend: azurerm
- Resource group: dedicated Terraform state resource group
- Storage account: dedicated state storage account
- Container: tfstate
- State key: incident-triage-agent/dev.tfstate
- Locking: Azure Blob Storage lease-based state locking

## Security

- Enable storage account encryption.
- Restrict storage network access.
- Use Microsoft Entra ID authentication.
- Grant least-privilege access to state storage.
- Never commit state files, credentials, or backend secrets.
- Enable blob versioning and soft delete.

## Bootstrap Sequence

1. Configure an Azure budget alert.
2. Review expected Azure costs.
3. Create the state storage infrastructure separately.
4. Configure the AzureRM backend.
5. Initialize Terraform with the remote backend.
6. Only then begin provisioning application infrastructure.

## Current Status

Terraform skeleton only.

No Azure resources have been provisioned.
No remote backend has been initialized.
