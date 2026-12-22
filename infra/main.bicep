// TEMPLATE, NOT YET DEPLOYED OR COMPILED. Review it before use; these resources can incur charges.
// az deployment group create -g <resource-group> -f infra/main.bicep -p prefix=<short-lowercase-name>
@minLength(3)
@maxLength(10)
param prefix string
param location string = resourceGroup().location

var suffix = uniqueString(resourceGroup().id)

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: take('${prefix}${suffix}', 24)
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    isHnsEnabled: true // Data Lake Storage Gen2
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
}

resource blob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource container 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blob
  name: 'demo'
}

resource factory 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: '${prefix}-adf-${suffix}'
  location: location
  identity: { type: 'SystemAssigned' }
}

resource databricks 'Microsoft.Databricks/workspaces@2024-05-01' = {
  name: '${prefix}-dbx'
  location: location
  sku: { name: 'premium' }
  properties: {
    managedResourceGroupId: subscriptionResourceId('Microsoft.Resources/resourceGroups', '${prefix}-dbx-managed-${suffix}')
  }
}

output storageAccount string = storage.name
output factoryName string = factory.name
output workspaceUrl string = databricks.properties.workspaceUrl
