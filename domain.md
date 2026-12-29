# Domain cutover: rapidfinil.site

Registrar: Truehost. Hosting: Railway (single service — nginx serving
frontend + proxying API, see `compose.yaml`).

## 1. Railway side

1. Open the project on railway.app → select the service.
2. Settings → Networking (may be labeled "Domains").
3. **+ Custom Domain** → `www.rapidfinil.site`. Railway shows a target
   (e.g. `xxxx.up.railway.app`) and the record type to use — usually CNAME.
4. **+ Custom Domain** → `rapidfinil.site` (apex). Railway gives a record
   for this too, sometimes requiring CNAME flattening/ALIAS support.

Use whatever exact values Railway's dashboard actually displays — don't
reuse placeholder values from this doc.

**Actual values Railway gave for `www.rapidfinil.site`** (captured
2026-09-14):

| Type | Name | Value |
|---|---|---|
| CNAME | `www` | `cqnsnuwq.up.railway.app` |
| TXT | `_railway-verify.www` | `railway-verify=90d3fc0fcb1c8727923efa81c7c2f59395b07eb4992d9f5b850e0463283a1810` |

## 2. Truehost DNS provisioning is broken — switching to Cloudflare

**Diagnosis (2026-09-14):** the domain's registered nameservers
(`ns1.cloudoon.com`, `ns2.cloudoon.net`, `ns3.cloudoon.org`) all respond
`REFUSED` when queried directly for `rapidfinil.site` — no zone is
actually provisioned there, regardless of what Truehost's "DNS
Management" panel shows. This is why the panel showed "An issue was
encountered while updating the DNS records" and why nothing (not even the
pre-existing parking A records) ever resolved publicly. This is a
Truehost backend bug, not fixable from the zone editor.

**Fix: move DNS to Cloudflare (free plan), keep the domain registered at
Truehost.**

1. Sign up free at cloudflare.com, add site `rapidfinil.site`.
2. Cloudflare scans/imports existing records and gives you 2 nameservers
   (e.g. `aida.ns.cloudflare.com`, `walt.ns.cloudflare.com`).
3. In Truehost: domain settings → **Nameservers** (not the DNS Management
   zone editor) → replace with Cloudflare's two nameservers.
4. Wait for propagation (can take a few hours).
5. In Cloudflare's DNS tab, add:
   - CNAME `www` → `cqnsnuwq.up.railway.app`
   - TXT `_railway-verify.www` → `railway-verify=90d3fc0fcb1c8727923efa81c7c2f59395b07eb4992d9f5b850e0463283a1810`
6. Once `www.rapidfinil.site` verifies in Railway, add the bare
   `rapidfinil.site` as a second custom domain in Railway, then add its
   record as a CNAME in Cloudflare too — Cloudflare flattens CNAMEs at
   the apex automatically, unlike Truehost's zone editor.

### Old Truehost zone editor notes (kept for reference, no longer the path)

Truehost client area → domain → DNS Management / Zone Editor.

The zone came pre-populated with NameSilo domain-connect parking records:
A records on both `www` and `@`, plus a `_domainconnect` SPF/TXT record.
**A name can't hold both an A record and a CNAME at once**, so the `www`
A records had to be deleted before the CNAME above could be added — this
is what caused Truehost's "issue encountered while updating" error on the
first attempt.

- Delete the two `www` A records (172.232.24.161, 172.234.25.42) — leave
  the `@` (apex) A records alone until step 4 below is reached.
- Add the CNAME and TXT records from the table above, one at a time
  (saving each separately avoided the panel error).
- Apex `rapidfinil.site`: cPanel-style zone editors often don't support
  CNAME/ALIAS at the root, and `@` already has 3 parking A records to
  remove first. Once the `www` CNAME verifies, add `rapidfinil.site` as a
  second custom domain in Railway to get its required record(s), then:
  - **Preferred fix:** delegate DNS to Cloudflare (free plan) — change
    nameservers at Truehost to Cloudflare's. Cloudflare supports CNAME
    flattening at the apex and pairs cleanly with Railway. Domain stays
    registered at Truehost either way.
  - **Alternative:** make `www.rapidfinil.site` the primary domain and use
    Truehost's domain-forwarding/redirect feature to 301
    `rapidfinil.site` → `www.rapidfinil.site`.

## 3. After DNS propagates

- Railway's dashboard flips the domain status to "Active" once it verifies
  DNS and auto-issues the TLS cert (no manual cert work). Minutes to ~24h.
- `backend/app/core/config.py:16` — `cors_allow_origin_regex` (env var
  `CORS_ALLOW_ORIGIN_REGEX`) defaults to localhost-only. If Railway's env
  currently overrides it to match the old domain, update the override to
  match `rapidfinil.site`.
- Blockonomics has a fixed callback URL configured in its dashboard:
  `https://<domain>/api/v1/webhooks/payments/blockonomics` (see
  `backend/app/core/config.py:29-33`). Update it to the new domain or
  crypto payment webhooks will silently stop arriving.

## Status (as of 2026-09-15)

- [x] `www.rapidfinil.site` custom domain added in Railway (CNAME target
      `cqnsnuwq.up.railway.app`)
- [x] Cloudflare account created, site added, CNAME + TXT records added
      for `www` (both set to DNS only / grey cloud, not proxied)
- [x] Truehost nameservers updated to `alla.ns.cloudflare.com` /
      `rommy.ns.cloudflare.com` (confirmed saved in Truehost's panel)
- [ ] Registry-level NS propagation to Cloudflare — as of 2026-09-15,
      `dig +trace rapidfinil.site NS` still returns the old
      `ns1/2/3.cloudoon.*` servers. Waiting on this (up to ~24-48h).
- [ ] Apex `rapidfinil.site` added as a second custom domain in Railway
      (not done yet — do this once `www` verifies, or in parallel)
- [ ] Apex CNAME/TXT added in Cloudflare
- [ ] Domain verified/Active in Railway, TLS issued
- [ ] `CORS_ALLOW_ORIGIN_REGEX` updated (if applicable)
- [ ] Blockonomics callback URL updated
