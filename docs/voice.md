# Voice-first offer flow

The realtor talks to the host AI. The host AI runs the commands in this repo. This repository does not record audio, recognize speech, or speak. Grok Bot voice is the primary host. ChatGPT voice and Claude voice can be used where that session can hear the realtor and run, or hand off, the commands.

## Host limits

- Grok Bot can take a voice call and run the repo commands when the workspace and Python environment are available.
- ChatGPT and Claude voice can hold the conversation. They can run the commands only if that session can execute them. If it cannot, the assistant prepares the offer JSON and the realtor, or a connected agent, runs the commands.
- Speech can mishear names, prices, and dates. Confirm any name or number that is ambiguous or easy to mishear.
- A spoken "okay" or "sounds good" is not approval to send. Approval must be an explicit yes after the key terms are read back.

## Turn rules

- Use short spoken turns.
- Ask one question at a time.
- Ask only for required fields that are still missing.
- Look up the client before asking for contact details that are already in the CRM.
- If a client or listing-agent name matches more than one record, read the choices and ask which one.
- Confirm the property address, price, earnest money, closing date, concessions, and expiration before drafting.
- Read the key terms back before asking for approval.
- Do not send for signature, and do not email the listing agent, until the realtor gives an explicit spoken approval.
- After approval, run the approve command, then the send command.

## Sample script

Fake client: Alex Buyer, with co-buyer Jordan Buyer. Fake listing agent: Lee Lister. Fake property: 123 Sample Street.

Realtor: Alex Buyer wants to make an offer on 123 Sample Street.

Assistant: I found Alex Buyer, with co-buyer Jordan Buyer. Is that the right client?

Realtor: Yes.

Assistant: What is the offer price?

Realtor: Two fifty.

Assistant: I heard two hundred fifty thousand. Is that right?

Realtor: Yes.

Assistant: What earnest money should I use?

Realtor: One percent.

Assistant: Closing date?

Realtor: March 15, 2026.

Assistant: Seller concessions?

Realtor: Three percent.

Assistant: When should the offer expire?

Realtor: February 3 at 5 PM.

Assistant: Is this dual agency? Was the house built before 1978? Will a third party hold the earnest money?

The assistant asks those only if the package config marks them conditional and the deal record does not already answer them.

Assistant: Here are the key terms. Alex Buyer and Jordan Buyer. 123 Sample Street, Jackson. Offer price $250,000. Earnest money 1 percent. Closing March 15, 2026. Seller concessions 3 percent. Offer expires February 3 at 5 PM. Listing agent Lee Lister. Do you approve sending this offer to Alex and Jordan for signature?

Realtor: Yes, send it.

Only after that explicit yes does the assistant approve the checklist and send the DocuSign envelope.

When DocuSign completes, the assistant tells the realtor the signed package is saved and reads the draft email to Lee Lister. It sends that email only after another explicit yes.
