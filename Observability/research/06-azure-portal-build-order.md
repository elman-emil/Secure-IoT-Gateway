# Building the pipeline in the Azure portal

Every service follows the same routine: open the resource group, **+ Create**, search the service, fill the Basics tab (subscription, resource group, name, same region, tier), **Review + create**, **Create**.

## Order
1. **IoT Hub** (lowest tier or Free). Devices -> Add device -> device ID and authentication type (symmetric key for a first test, X.509 later).
2. **Service Bus** namespace. Queues -> + Queue (for example `telemetry`), sessions and duplicate detection off.
3. **Route** IoT Hub to the queue: Message routing -> Custom endpoints -> Service Bus queue, then Routes -> source "Device telemetry".
4. **Database** (per the team decision), smallest tier, budget alert set.
5. **Function App** with Application Insights on. Identity -> System assigned -> On. Deploy code from VS Code (Azure Functions extension).
6. **Roles**: Access control (IAM) -> Add role assignment.
   - Queue: processing Function is Azure Service Bus Data Receiver, IoT Hub identity is Data Sender.
   - Database: create a database user per Function identity and grant INSERT / SELECT.
7. **SignalR Service** in Serverless mode, plus the role for the Function.
8. **APIM** (provisioning can take a long time), add the API, add a `validate-jwt` policy.
9. **Monitoring**: Diagnostic settings on each resource -> Log Analytics workspace.

## Test
1. Send a message: `az iot device send-d2c-message` (needs the `azure-iot` CLI extension).
2. Check the queue message count in Service Bus.
3. Check the Function's Monitor tab for a run.
4. Check the database for a new row.

## Catches
- Role assignments will likely need the university engineer.
- Button names vary slightly, and Azure Policy may block some tiers or regions.
- Split the work across the team; the integrator owns the IoT Hub, Service Bus, monitoring and the end-to-end test.
