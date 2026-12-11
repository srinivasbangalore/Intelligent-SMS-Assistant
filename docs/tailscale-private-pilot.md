# Private iPhone-to-Windows pilot with Tailscale

This guide replaces a public tunnel for the personal pilot. It keeps the FastAPI service bound to Windows loopback and uses Tailscale Serve to provide HTTPS only to devices authorized in the same tailnet.

This is a development/personal-pilot topology, not the final multi-user production deployment.

## Security properties and limits

- The FastAPI process listens only on `127.0.0.1:8000`; it is not directly listening on the LAN interface.
- Tailscale Serve proxies HTTPS requests from the tailnet to the loopback service. Serve is private to the tailnet; do **not** use Tailscale Funnel.
- Tailscale encrypts device-to-device traffic. Serve additionally provides HTTPS for clients and APIs that expect TLS.
- Keep the existing participant-specific Shortcut ingestion bearer token. Tailscale network membership is an additional boundary, not a replacement for API authentication.
- Do not expose Ollama (normally port 11434), SQLite files, Windows file sharing, RDP, or the FastAPI development server directly to the internet.
- Anyone who can add a device to the tailnet may gain network reachability unless the tailnet policy prevents it. Review device approvals and access rules before adding other users/devices.
- Tailscale's coordination service manages device identity and connection setup. Traffic is end-to-end encrypted; when a direct peer connection is unavailable, encrypted traffic can traverse a relay.
- Enabling Tailscale HTTPS certificates publishes the device name and tailnet DNS name in public certificate-transparency logs. Rename the Windows device to a non-sensitive generic name before enabling HTTPS. This reveals the names, not the private service or its content.

## 1. Install and sign in

1. Download Tailscale only from https://tailscale.com/download.
2. Install Tailscale on the Windows development PC.
3. Install Tailscale from the App Store on the iPhone.
4. Sign in to both devices using the same personal Tailscale account.
5. In the Tailscale admin console, confirm that only the intended Windows PC and iPhone are listed.
6. Enable device approval if available for the account. Do not share either device with other users.
7. Do not enable Funnel, subnet routing, exit-node operation, or public sharing for this pilot.

Official setup: https://tailscale.com/kb/1017/install/

## 2. Restrict the tailnet

A newly created tailnet can allow devices to communicate by default. Do not assume that merely installing Tailscale creates a least-privilege policy.

Before connecting real message data:
1. Open the Tailscale admin console's Access controls page.
2. Review the policy and remove broad allow-all access.
3. Create a least-privilege grant that allows only the intended iPhone device/user to reach the Windows device on TCP 443. Do not grant access to all ports.
4. Keep device approval enabled and review new devices before approving them.
5. Disable device sharing for the Windows host and do not invite other users to this personal pilot.

Tailscale recommends grants for new access policies. Review the official policy examples before editing: https://tailscale.com/docs/features/access-control

If you are not comfortable editing the policy safely, stop here and ask for help before sending message content. A policy mistake can either lock out your iPhone or grant broader access than intended.

## 3. Run FastAPI on loopback only

On Windows, start the backend from the project directory. Keep the existing token and consent environment variables configured as described in [automatic-shortcut-ingestion.md](automatic-shortcut-ingestion.md).

From the `backend` directory:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Do not use `--host 0.0.0.0` for this topology. Confirm locally on Windows that `http://127.0.0.1:8000/docs` opens.

## 4. Configure private HTTPS with Tailscale Serve

1. Rename the Windows machine in the Tailscale admin console to a generic, non-identifying name before enabling HTTPS certificates.
2. In the Tailscale admin console, open DNS settings. Enable MagicDNS and HTTPS certificates only after reviewing the certificate-transparency disclosure. The device name and tailnet DNS name become publicly visible in certificate-transparency logs.
3. Open PowerShell **as Administrator**.
4. Run:

```powershell
tailscale serve 8000
```

5. Follow any interactive prompt to enable Serve/HTTPS. Use the displayed `https://<device>.<tailnet>.ts.net` URL.
6. Verify the Serve status shows a proxy to `http://127.0.0.1:8000` and that the service is available within the tailnet.
7. Do not run `tailscale funnel`. Funnel makes a service publicly reachable; Serve is the private option.

Official documentation: https://tailscale.com/docs/features/tailscale-serve

## 5. Verify from the iPhone

1. Confirm Tailscale is connected on the iPhone.
2. Open Safari and visit the exact HTTPS URL shown by `tailscale serve`, adding `/docs`.
3. Confirm the FastAPI docs page loads.
4. Turn Tailscale off on the iPhone and retry. The page should no longer be reachable.
5. Turn Tailscale back on.
6. Before sending real message content, verify the API rejects missing/invalid Shortcut bearer tokens and accepts only the configured ingestion token.

The docs page is for a pilot only. Before production, disable or protect interactive API documentation and add production deployment controls.

## 6. Shortcut endpoint

Use the Tailscale Serve HTTPS URL as the Shortcut's API base URL:

```text
https://<device>.<tailnet>.ts.net/v1/ingest/messages
```

Keep the existing dedicated Shortcut-only bearer token in the Authorization header. Never use the full app token in a Shortcut. Do not share the Shortcut or screenshots containing its headers.

## Stop / revoke access

- Stop the Serve process with Ctrl+C if it is running in the foreground, or inspect and reset the Serve configuration using the current `tailscale serve --help` commands.
- Disconnect or remove a lost iPhone from the Tailscale admin console immediately.
- Rotate the participant's Shortcut ingestion token if the Shortcut or phone may have been exposed.
- Stop FastAPI when not testing.
- Keep Windows Defender Firewall enabled. Do not add a public inbound firewall rule or router port forward.

## Production boundary

This approach is for the owner's personal pilot. It is not suitable as the customer-facing architecture for a scalable multi-user service: requiring every customer to join the developer's tailnet is not acceptable. The production system should move to a hardened hosted API with per-user/device credentials, tenant isolation, audit logs, rate limits, retention/deletion controls, backups, and independent security testing.
