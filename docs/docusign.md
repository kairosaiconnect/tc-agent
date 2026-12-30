# DocuSign setup

DocuSign is the e-signature provider for this pack. Use the agent's own DocuSign account. The integration places signature, initial, and date tabs and sends the envelope only after the agent approves the checklist.

Prices and plan features change. Confirm the current plan on DocuSign's real estate pricing page before you buy: https://ecom.docusign.com/plans-and-pricing/real-estate

## Which plan includes the API

NAR members can use **DocuSign for REALTORS**. As listed by DocuSign in October 2026, that plan is **$20 per user per month billed annually** ($240 per user per year) or **$35 per user per month** on a monthly plan with no annual contract. It includes unlimited envelope sends, subject to DocuSign's Reasonable Use Policy. DocuSign's US real estate pricing table lists a developer account and industry-leading APIs as included on the REALTORS plan.

**Real Estate Starter** does not include a developer account or the API. Starter is listed at $10 per month billed annually, or $15 per month, with 5 envelope sends per month.

DocuSign's developer pricing FAQ says developer plans are specifically intended for developers and are priced based on API features and the volume of envelopes sent through API calls. The same FAQ says eSignature plans are designed for use with and through the DocuSign web app, DocuSign-built integrations, and partner-built integrations. Those two pages do not say the same thing about API sending on a real estate plan. Before you rely on a paid plan for live sends, confirm with DocuSign that the plan allows this integration to create and send envelopes through the API.

The free developer sandbox works for testing. Developer-account envelopes are not valid for legal purposes.

Association forms are available on Starter, Real Estate, REALTORS, and Enhanced plans, based on membership identification. DocuSign says those forms are available in the United States only, and not in every state.

NAR's member page says DocuSign is the National Association of REALTORS official and exclusive provider of electronic signature services under NAR REALTOR Benefits: https://www.nar.realtor/realtor-benefits-program/technology/docusign

Sign up for the member plan at https://www.docusign.com/nar or from the NAR member page. Have the NAR member ID ready.

## Developer sandbox first

1. Create a free DocuSign developer account at https://developers.docusign.com. Developer-account envelopes are for testing. They are not a substitute for a paid production plan.
2. In the developer account, open **Apps and Keys**.
3. Create an app and copy the **integration key**. This is the OAuth client id.
4. Add a redirect URI you control, for example `https://localhost/docusign/callback`. The consent step needs a redirect URI even when you use JWT.
5. Copy the **User ID**. It is a GUID, not the email address.
6. Choose one auth method below.
7. Put the values in `.env`. Never commit `.env` or the private key.
8. Send a test envelope in the sandbox. Confirm the tabs land on the right lines.
9. When the sandbox flow works, complete DocuSign's one-time **go-live** review for the integration key. After go-live, point the app at the production account: auth host `account.docusign.com`, and the account base URI returned by DocuSign userinfo, instead of `https://demo.docusign.net/restapi`. Production also needs the production RSA key or client secret, and consent again if DocuSign asks for it.

## JWT grant

JWT is the better fit for an agent that sends after approval without a browser login each time.

1. On Apps and Keys, generate an RSA key pair for the integration key. Save the private key outside the repo.
2. Set:

```bash
DOCUSIGN_ACCOUNT_ID=your-api-account-id
DOCUSIGN_INTEGRATION_KEY=your-integration-key
DOCUSIGN_USER_ID=your-user-guid
DOCUSIGN_PRIVATE_KEY_PATH=/absolute/path/to/docusign-private.key
DOCUSIGN_BASE_URL=https://demo.docusign.net/restapi
DOCUSIGN_AUTH_HOST=account-d.docusign.com
```

3. Grant consent once. Print the URL and open it while signed in as the DocuSign user:

```bash
python3 -m tc_agent docusign-consent-url --redirect-uri "https://localhost/docusign/callback"
```

The consent URL asks for the `signature` and `impersonation` scopes. After you accept, the browser may show a page that cannot load. That is expected. Consent is stored by DocuSign.

4. Mint a token:

```bash
python3 -m tc_agent docusign-jwt
```

The token is cached in `.docusign-token.json`, which is gitignored. The send command mints a new token when the cache is empty or expired.

## Authorization-code grant

Use this if you prefer a browser login and a refresh token.

1. On Apps and Keys, add a secret key for the integration key.
2. Set `DOCUSIGN_INTEGRATION_KEY`, `DOCUSIGN_CLIENT_SECRET`, and `DOCUSIGN_ACCOUNT_ID`.
3. Open the consent URL from `docusign-consent-url`.
4. Copy the `code` query parameter from the redirect.
5. Exchange it:

```bash
python3 -m tc_agent docusign-exchange --code "PASTE_CODE" --redirect-uri "https://localhost/docusign/callback"
```

A short-lived `DOCUSIGN_ACCESS_TOKEN` still works for a manual sandbox check. It expires, so JWT or the authorization-code grant is the durable setup.

Without an account id and a token, `send` stays in dry-run and writes the envelope preview.

## What the send does

- Builds one envelope for the whole approved package.
- Uses separate documents by default, or one merged PDF when `docusign_document_mode` is `merged` or you pass `--document-mode merged`.
- Places `signHere`, `initialHere`, and `dateSigned` tabs from the field maps, by PDF-point coordinates or by anchor text.
- Routes the buyer before the co-buyer. Pass `--signer "Buyer,Name,email"` and, when there is a co-buyer, `--signer "Buyer2,Name,email"`. Pass `--signer "Licensee,Name,email"` when a form needs the agent's signature. If Licensee is omitted, send fills the agent name and email from brokerage setup, or stops if those values are missing. An optional fourth value sets the routing order. A single-buyer deal can omit Buyer2.
- Sends only after `approve`.
- If `TC_WEBHOOK_PUBLIC_URL` is set, the envelope includes an `eventNotification` for the completed event, posted to `/webhooks/docusign`. You can also point account-level DocuSign Connect at that URL.
- If webhooks are not reachable, `python3 -m tc_agent poll` checks envelope status.
- On completion, downloads the combined signed PDF and the certificate of completion into `transactions/<address>/signed/`.

```bash
python3 -m tc_agent serve-webhooks --port 8787
python -m tc_agent send transactions/<address> --signer "Buyer,Alex Buyer,alex.buyer@example.com" --signer "Buyer2,Jordan Buyer,jordan.buyer@example.com" --signer "Licensee,Alex Agent,alex.agent@example.com"
```
