@description('Short lowercase prefix used to name all resources (3-14 chars).')
@minLength(3)
@maxLength(14)
param namePrefix string = 'decklens'

param location string = resourceGroup().location

@description('Container image tag deployed to the Web App. The CI/CD pipeline overrides this after pushing the image.')
param imageTag string = ''

param planSku string = 'P0v3'

@description('Keep the app loaded when idle. The pipeline turns this off for staging.')
param alwaysOn bool = true

var suffix = uniqueString(resourceGroup().id)
var acrName = toLower('${namePrefix}${suffix}')
var planName = '${namePrefix}-plan'
var webAppName = '${namePrefix}-${suffix}'
var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  kind: 'linux'
  sku: { name: planSku }
  properties: { reserved: true }
}

resource web 'Microsoft.Web/sites@2023-12-01' = {
  name: webAppName
  location: location
  kind: 'app,linux,container'
  identity: { type: 'SystemAssigned' }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: empty(imageTag) ? 'DOCKER|mcr.microsoft.com/appsvc/staticsite:latest' : 'DOCKER|${acr.properties.loginServer}/decklens:${imageTag}'
      acrUseManagedIdentityCreds: true
      alwaysOn: alwaysOn
      healthCheckPath: '/'
      appSettings: [
        { name: 'WEBSITES_PORT', value: '3000' }
        { name: 'WEBSITES_ENABLE_APP_SERVICE_STORAGE', value: 'true' }
        { name: 'WEBSITES_CONTAINER_START_TIME_LIMIT', value: '1800' }
        { name: 'DOCKER_REGISTRY_SERVER_URL', value: 'https://${acr.properties.loginServer}' }
      ]
    }
  }
}

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, web.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output acrName string = acr.name
output webAppName string = web.name
output webAppUrl string = 'https://${web.properties.defaultHostName}'
