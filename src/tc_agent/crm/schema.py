"""Notion CRM schema and the offer JSON fields it maps onto."""

from __future__ import annotations

CLIENT_PROPERTIES = {
    "Name": "title",
    "Email": "email",
    "Phone": "phone_number",
    "Co-Buyer Name": "rich_text",
    "Co-Buyer Email": "email",
    "Mailing Address": "rich_text",
    "Client Type": "select",
    "Lender Name": "rich_text",
    "Lender Email": "email",
    "Pre-Approval Amount": "number",
    "Status": "select",
}

# Used only when creating a new Clients database. Existing databases keep their own options.
CLIENT_STATUS_OPTIONS = ["Active", "Inactive"]

AGENT_PROPERTIES = {
    "Name": "title",
    "Brokerage": "rich_text",
    "Email": "email",
    "Phone": "phone_number",
    "License Number": "rich_text",
}

DEAL_STATUSES = [
    "Drafting",
    "Awaiting Review",
    "Out for Signature",
    "Signed",
    "Sent to Listing Agent",
    "Counter Received",
    "Under Contract",
    "Closed",
    "Dead",
]

CLIENT_TYPES = ["Buyer", "Seller", "Both"]

# Deal property -> offer JSON key. Relations are resolved separately.
DEAL_TO_OFFER = {
    "Property Address": "property_address",
    "City": "city",
    "Zip": "zip",
    "County": "county",
    "Legal Description": "legal_description",
    "Year Built": "year_built",
    "Seller Name": "seller_name",
    "Offer Price": "purchase_price",
    "Earnest Money": "earnest_money",
    "Closing Date": "closing_date",
    "Seller Concessions": "seller_concessions",
    "Offer Expiration": "offer_expires",
    "Notes": "notes",
}

CLIENT_TO_OFFER = {
    "Name": "buyer_name",
    "Email": "buyer_email",
    "Phone": "buyer_phone",
    "Co-Buyer Name": "buyer_name_2",
    "Co-Buyer Email": "buyer_email_2",
    "Mailing Address": "buyer_mailing_address",
    "Lender Name": "lender_name",
    "Lender Email": "lender_email",
    "Pre-Approval Amount": "preapproval_amount",
}

AGENT_TO_OFFER = {
    "Name": "listing_agent",
    "Brokerage": "listing_brokerage",
    "Email": "listing_agent_email",
    "Phone": "listing_agent_phone",
    "License Number": "listing_agent_license",
}
