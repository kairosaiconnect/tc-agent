# Notion CRM

The client store is pluggable. `crm.provider` in `config/brokerage.yaml` is `local` or `notion`. `CRM_PROVIDER` in the environment overrides that.

Local JSON is for demos and tests. Copy `examples/crm-demo.json` to `crm/store.json`.

Notion uses the Notion API. Set:

- `NOTION_TOKEN`
- `NOTION_CLIENTS_DATABASE_ID`
- `NOTION_AGENTS_DATABASE_ID`
- `NOTION_DEALS_DATABASE_ID`

Without those values, Notion commands stay in dry-run.

## Schema

Use these property names exactly.

**Clients:** Name (title), Email, Phone, Co-Buyer Name, Co-Buyer Email, Mailing Address, Client Type (Buyer/Seller/Both), Lender Name, Lender Email, Pre-Approval Amount, Status.

**Agents:** Name (title), Brokerage, Email, Phone, License Number.

**Deals:** Property Address (title), Client (relation to Clients), Listing Agent (relation to Agents), City, Zip, County, Legal Description, Year Built, Seller Name, Offer Price, Earnest Money, Closing Date, Seller Concessions, Offer Expiration, Status, Notes.

Deal Status values: Drafting, Awaiting Review, Out for Signature, Signed, Sent to Listing Agent, Counter Received, Under Contract, Closed, Dead.

## Create the databases

1. Create a Notion internal integration and copy the token to `NOTION_TOKEN`.
2. Create or open a parent page and share it with the integration.
3. Copy the page id into `NOTION_PARENT_PAGE_ID`.
4. Preview the schema:

```bash
python3 -m tc_agent crm-setup-notion --dry-run
```

5. Create the databases:

```bash
python3 -m tc_agent crm-setup-notion --parent-page-id "PAGE_ID"
```

6. Put the three database ids in `.env`.

The setup command creates Clients and Agents first, then Deals with relations to those databases.

## Commands

```bash
python3 -m tc_agent crm-lookup-client "Alex Buyer"
python3 -m tc_agent crm-lookup-agent "Lee Lister"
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
