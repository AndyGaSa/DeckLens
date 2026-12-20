@description('Short lowercase prefix used to name all resources (3-14 chars).')
@minLength(3)
@maxLength(14)
param namePrefix string = 'decklens'

param location string = resourceGroup().location

@description('Container image tag to deploy. The CI/CD pipeline overrides this after pushing the image. Empty deploys a placeholder image so the registry can be created first.')
param imageTag string = ''

@description('Minimum replicas. 0 scales to zero when idle (cheapest, cold start on first request). The pipeline uses 1 for production.')
@minValue(0)
@maxValue(5)
param minReplicas int = 0

@minValue(1)
@maxValue(5)
param maxReplicas int = 2

var suffix = uniqueString(resourceGroup().id)
var acrName = toLower('${namePrefix}${suffix}')
var appName = '${namePrefix}-${suffix}'
var envName = '${namePrefix}-env'
var identityName = '${namePrefix}-pull-${suffix}'
var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var placeholder = empty(imageTag)

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

// A user-assigned identity exists before the app, so the role can be granted
// before the app first tries to pull from the registry.
resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
}

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, pullIdentity.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: envName
  location: location
  properties: {}
}

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: appName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${pullIdentity.id}': {} }
  }
  dependsOn: [acrPull]
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: {
        external: true
        targetPort: placeholder ? 80 : 3000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        {
          server: acr.properties.loginServer
          identity: pullIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'decklens'
          image: placeholder ? 'mcr.microsoft.com/k8se/quickstart:latest' : '${acr.properties.loginServer}/decklens:${imageTag}'
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
        rules: [
          {
            name: 'http'
            http: { metadata: { concurrentRequests: '20' } }
          }
        ]
      }
    }
  }
}

output acrName string = acr.name
output appName string = app.name
output appUrl string = 'https://${app.properties.configuration.ingress.fqdn}'
