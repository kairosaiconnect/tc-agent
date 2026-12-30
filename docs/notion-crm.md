# Notion CRM

The client store is pluggable. `crm.provider` in `config/brokerage.yaml` is `local` or `notion`. The setup interview writes that value. Leave `CRM_PROVIDER` blank in `.env` so that choice takes effect. If `CRM_PROVIDER` is set to a non-empty value, the environment overrides `config/brokerage.yaml`.

Local JSON starts empty. Add a client with `python -m tc_agent crm-add-client --name "Alex Buyer"` and a listing agent with `python -m tc_agent crm-add-agent --name "Lee Lister"`. `examples/crm-demo.json` is for tests only. Do not copy those demo clients into a real store.

Notion uses the Notion API. Set:

- `NOTION_TOKEN`
- `NOTION_CLIENTS_DATABASE_ID`
- `NOTION_AGENTS_DATABASE_ID`
- `NOTION_DEALS_DATABASE_ID`

Without those values, Notion commands stay in dry-run.

## Schema

Use these property names exactly.

**Clients:** Name (title), Email (email), Phone (phone), Co-Buyer Name, Co-Buyer Email (email), Mailing Address, Client Type (select: Buyer/Seller/Both), Lender Name, Lender Email (email), Pre-Approval Amount (dollar number), Status (select).

**Agents:** Name (title), Brokerage, Email (email), Phone (phone), License Number.

**Deals:** Property Address (title), Client (relation to Clients), Listing Agent (relation to Agents), City, Zip, County, Legal Description, Year Built (number), Seller Name, Offer Price (dollar number), Earnest Money (dollar number), Closing Date (date), Seller Concessions (dollar number), Offer Expiration (date), Status (select), Notes.

The reader follows the property type on the database. Earnest Money and Seller Concessions may be dollar numbers, as in the demo databases, or rich text, as in databases created by the earlier setup command. When the property is a number, a percent such as `1%` or `3%` is converted to dollars from Offer Price before it is written. A text property keeps the original percent or dollar text.

Deal Status values: Drafting, Awaiting Review, Out for Signature, Signed, Sent to Listing Agent, Counter Received, Under Contract, Closed, Dead.

## Create the databases

1. Create a Notion internal integration. Put the token in `NOTION_TOKEN` in `.env`. Do not paste the token into chat.
2. Create or open a parent page and share it with the integration.
3. Copy the page id into `NOTION_PARENT_PAGE_ID` in `.env`.
4. Preview the schema:

```bash
python3 -m tc_agent crm-setup-notion --dry-run
```

5. Create the databases:

```bash
python3 -m tc_agent crm-setup-notion --parent-page-id "PAGE_ID"
```

6. Put the three database ids in `.env`. Do not paste tokens into chat.

The setup command creates Clients and Agents first, then Deals with relations to those databases.

## Commands

```bash
python3 -m tc_agent crm-lookup-client "Alex Buyer"
python3 -m tc_agent crm-add-client --name "Alex Buyer" --email "alex.buyer@example.com"
python3 -m tc_agent crm-lookup-agent "Lee Lister"
python3 -m tc_agent crm-add-agent --name "Lee Lister" --email "lee.lister@example.com"
python3 -m tc_agent crm-deal examples/sample-deal.json
python3 -m tc_agent crm-status "123 Sample Street" "Awaiting Review"
```

Lookup is fuzzy. If more than one name is close, the command returns `ambiguous` and the assistant must ask which person was meant.

`crm-deal` writes `transactions/<address>/offer.json` using the existing offer fields:

- Client Name -> `buyer_name`
- Co-Buyer Name -> `buyer_name_2`
- Offer Price -> `purchase_price`
- Earnest Money -> `earnest_money`
- Closing Date -> `closing_date`
- Seller Concessions -> `seller_concessions`
- Offer Expiration -> `offer_expires`
- Listing agent Name, Brokerage, Email, Phone, and License Number -> `listing_agent`, `listing_brokerage`, `listing_agent_email`, `listing_agent_phone`, `listing_agent_license`

A Year Built before 1978 sets the lead-paint condition, but the assistant still confirms conditional forms before filling.
