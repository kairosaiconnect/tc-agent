# Get your state forms

This repository does not include blank contract PDFs. Those forms are provided to members by the state association or the broker, and they are not redistributed here.

1. Sign in to the source your broker uses for current forms.
2. Download the blank PDFs you are licensed to use. Use the current revision.
3. Save buyer-side blanks in `templates/buyer/` and listing-side blanks in `templates/listing/`.
4. For the Mississippi starter pack, these filenames are recognized:

| Save as | Also accepted |
| --- | --- |
| `f1-contract.pdf` | `F1.pdf`, `MAR-F1-Contract-Sale-Purchase.pdf` |
| `f14-counter.pdf` | `F14.pdf`, `MAR-F14-Counter-Offer-Buyer.pdf` |
| `f27-buyer-disclosure.pdf` | `F27.pdf`, `MAR-F27-Buyer-Disclosure-Waiver.pdf` |
| `f10-dual-agency.pdf` | `F10.pdf`, `MAR-F10-Dual-Agency-Confirmation.pdf` |
| `mrec-working-with-broker.pdf` | `MREC.pdf`, `MREC-Working-with-Broker-Buyer.pdf` |
| `f8a-exclusive-buyer-agency.pdf` | `F8A.pdf`, `MAR-F8A-Exclusive-Buyer-Agency.pdf` |
| `f45-amendment.pdf` | `F45.pdf`, `MAR-F45-Amendment-to-Contract.pdf` |
| `f48-earnest-escrow.pdf` | `F48.pdf`, `MAR-F48-Earnest-Money-Escrow-Addendum.pdf` |
| `f50a-buyer-agency-amendment.pdf` | `F50A.pdf`, `MAR-F50A-Amendment-Buyer-Agency.pdf` |
| `blank-addendum.pdf` | `MAR-Blank-Addendum.pdf` |

5. If a form revision moved the blanks, remap it with `docs/mapping-new-forms.md`.
6. Listing forms are not mapped in v1. Add them the same way when you are ready.

`templates/**/*.pdf` is gitignored. Keep it that way.
