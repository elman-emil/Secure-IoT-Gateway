# Azure fundamentals (for our project)

## Service levels
| Level | You manage | Example in our project |
|---|---|---|
| IaaS (rent a machine) | OS, software, security, updates | A VM running a database |
| PaaS (rent a ready-made service) | Settings and data | IoT Hub, Service Bus, SignalR, Storage |
| Serverless (rent execution) | Only your code | Azure Functions |

Our pipeline is almost entirely PaaS and serverless: Microsoft runs the servers, the team configures and writes code.

## Azure Resource Manager (ARM)
Everything goes through ARM: the portal, the Azure CLI, VS Code and pipelines are all clients of it. For each request ARM checks:
1. Who are you? (Entra ID sign-in)
2. Are you allowed? (RBAC role at that scope)
3. Do the rules allow it? (Azure Policy, e.g. allowed regions)
If yes, it performs the action. Most "why can't I do X" problems are identity, role or policy.

## Hierarchy
```
Tenant (the university's Entra ID directory)
 └─ Subscription (billing and limits)
     └─ Resource group (folder for our team's resources)
         └─ Resource (an IoT Hub, a Function, a database ...)
```
Roles are assigned at a scope and flow downward. Our team has Contributor on its resource group: we can create and change resources there, but Contributor cannot assign roles.

## Identity
- People and workloads both have identities in Microsoft Entra ID.
- A Managed Identity is an identity Azure creates for a resource (for example a Function) with no password to store.
- RBAC connects an identity to a permission: "this Function's identity is Data Receiver on this queue."
- Devices are the exception: they use X.509 certificates checked by IoT Hub.
- RBAC roles control Azure resources. App roles (for example `viewer`, `admin`) control what a user may do inside our app. They are different things.

## How services talk
- Triggers: a Function sleeps until an event happens, for example a Service Bus message arrives.
- Requests: one service calls another over HTTPS. Every call carries an identity and is checked against a role.

## Monitoring
Diagnostic settings send each resource's logs and metrics to Log Analytics. Application Insights collects data from code (Functions). Azure Monitor holds metrics. KQL is the query language. Grafana can read all of these.

## Practical points
- Use the same region for everything, and one allowed by the university.
- Many resource names must be globally unique (storage accounts, Function apps). Agree on a convention such as `emdt-dev-<service>`.
- Some services bill by the hour while they exist (databases, APIM, some tiers). Set budget alerts first.
- Role assignments need the university engineer (Owner or User Access Administrator).
