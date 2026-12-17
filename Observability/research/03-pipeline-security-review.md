# Review of the Azure pipeline security diagram

## Strengths
- Least-privilege roles per hop (Data Receiver, Data Reader, SignalR service role).
- Device certificates at IoT Hub instead of shared passwords.
- Encryption everywhere: HTTPS between services, WSS to the browser.
- Live path (SignalR) separated from the query path (REST).
- No cloud-to-vehicle control path (read-only system).

## Gaps and questions
1. **Kong vs APIM.** Kong is not drawn; APIM is the Azure equivalent. Confirm the project goal is satisfied and record an ADR.
2. **User login.** The diagram secures service-to-service traffic but not the human: where do users sign in (Entra ID) and who validates the JWT (APIM)?
3. **Backend behind APIM.** APIM is a gateway; an HTTP-triggered API Function with a read role must sit behind it.
4. **SignalR token.** A negotiate Function must check the user's JWT.
5. **"Data Owner" on storage is too broad.** Writers need a narrower role (for example a Data Contributor role), readers a Data Reader role.
6. **Digital Twin.** Tables, blobs or a database are a "shadow" unless a twin model is defined. Confirm whether Azure Digital Twins is expected.
7. **Data source.** A simulator or CAN sniffer can send with a certificate; a Polestar API would be pulled by a connector with its own credentials. Decide MVP scope (simulator only).
8. **Observability.** Diagnostic settings, Log Analytics, Application Insights, the dead-letter queue and Grafana are not drawn. A correlation ID from APIM through the Functions is also missing.
9. **Smaller points.** IoT Hub routing to Service Bus with Entra ID needs a Data Sender role on the hub's identity. Location data is personal data under GDPR. Firewalls and private networking are later hardening.

## Questions for the tutor and engineer
- Is Kong still required, or does APIM satisfy the goal?
- Is a database acceptable for the Digital Twin, or is Azure Digital Twins expected?
- Who can assign RBAC roles for Managed Identity?
- Which services, tiers and regions does the university allow?
- Is the MVP simulator-only?
