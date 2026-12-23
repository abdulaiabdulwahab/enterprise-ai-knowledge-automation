#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1
mkdir -p data
sub=$(az account show --query id -o tsv)
if [[ ! -f data/azure.env ]]; then
  suffix=$(python -c 'import secrets; print(secrets.token_hex(5))')
  printf 'SUB=%s\nRG=rg-desk-p3-%s\nSTORE=desk%s\nDI=deskdi%s\n' "$sub" "$suffix" "$suffix" "$suffix" > data/azure.env
fi
source data/azure.env
[[ "$SUB" == "$sub" ]] || { echo "Restore subscription $SUB"; exit 1; }
region=canadacentral
echo "Target $SUB / $RG / $region"
me=$(az ad signed-in-user show --query id -o tsv)
for provider in Microsoft.Storage Microsoft.CognitiveServices; do
  az provider register --namespace "$provider" --wait -o none
done
az group create -n "$RG" -l "$region" --tags project=desk-phase3 -o none
az storage account show -g "$RG" -n "$STORE" -o none 2>/dev/null ||
  az storage account create -g "$RG" -n "$STORE" -l "$region" --sku Standard_LRS --kind StorageV2 --https-only true --min-tls-version TLS1_2 --allow-blob-public-access false -o none
az cognitiveservices account show -g "$RG" -n "$DI" -o none 2>/dev/null ||
  az cognitiveservices account create -g "$RG" -n "$DI" -l "$region" --kind FormRecognizer --sku S0 --custom-domain "$DI" --yes -o none
grant_role() {
  count=$(az role assignment list --scope "$1" --role "$2" --query "[?principalId=='$me'] | length(@)" -o tsv)
  if [[ "$count" == 0 ]]; then
    az role assignment create --assignee-object-id "$me" --assignee-principal-type User --role "$2" --scope "$1" -o none
  fi
}
grant_role "$(az storage account show -g "$RG" -n "$STORE" --query id -o tsv)" 'Storage Blob Data Contributor'
grant_role "$(az cognitiveservices account show -g "$RG" -n "$DI" --query id -o tsv)" 'Cognitive Services User'
for attempt in {1..20}; do
  if az storage container create --account-name "$STORE" --name scans --auth-mode login --public-access off -o none 2>data/container.log; then
    echo 'Set these in .env and restart the API'
    echo 'DOC_MODE=azure'
    echo "DI_ENDPOINT=https://$DI.cognitiveservices.azure.com"
    echo "BLOB_ACCOUNT=$STORE"
    exit 0
  fi
  echo "Waiting for storage access ($attempt/20)"
  sleep 15
done
cat data/container.log >&2
exit 1
