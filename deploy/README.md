# Put Architec on one server

These steps use a DigitalOcean Droplet with 1 GB of memory. The server keeps the audits and the bills on its own disk, so it needs no other database.

## Before you start

1. **Make a release.** In the Actions tab on GitHub, open **Release** and select **Run workflow** on `main`.
2. **Make the two images public**, only after the first release. On GitHub, open each package (`architec-web` and `architec-backend`), then **Package settings**, **Change visibility**, **Public**. The server can then get them without a password.

## Make the server

1. In DigitalOcean, make a Droplet with these settings:
   - Ubuntu 24.04, Basic, Regular CPU, 1 GB of memory.
   - Daily backups on.
   - IPv4 only.
   - Under **Advanced options**, **Add initialization scripts**, paste the full text of [cloud-init.yaml](cloud-init.yaml).
2. At the company where you registered the domain, make an A record with the IP address of the server.
3. After approximately 5 minutes, open the console of the server and write the settings:
   ```bash
   cloud-init status --wait
   nano /opt/architec/deploy/.env
   ```
   Set `SITE_ADDRESS` to your domain. Add the API keys here. Do not write them in the initialization script.
4. Start the site:
   ```bash
   systemctl start architec-update
   ```

The site is then at your domain, with HTTPS. The certificate can take some minutes after a change of the DNS record.

## Operation

| Task | Command or step |
| --- | --- |
| Update the site | Run the **Release** workflow. The server gets the release at 09:00 UTC. To get it immediately: `systemctl start architec-update` |
| Go back to an earlier release | Set `ARCHITEC_VERSION` in `.env` to the full commit ID of that release, then `systemctl start architec-update` |
| Use new settings | Change `.env`, then `systemctl start architec-update` |
| See the state | `cd /opt/architec/deploy && docker compose ps` |
| Read the log | `cd /opt/architec/deploy && docker compose logs --tail 100 backend` |
| Get back lost data | Restore a backup of the Droplet in DigitalOcean. You can lose the data of up to one day. |

Security updates of the server are automatic. If one needs a restart, the server restarts at 09:30 UTC. An update of the site stops the site for some seconds.

The server does not get changes of `compose.yaml` and `Caddyfile` automatically. If a release needs them, run `git -C /opt/architec pull` before the update.
