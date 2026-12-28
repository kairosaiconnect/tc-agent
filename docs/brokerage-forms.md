# Add a brokerage-private form

Brokerages often require their own forms. Those files stay out of git, the same way state blanks do.

## Flow

1. Save the blank PDF in `templates/brokerage/`. Use a short filename, for example `buyer-intake.pdf`.
2. Render a coordinate grid for each page:

```bash
python3 -m tc_agent grid templates/brokerage/buyer-intake.pdf --page 1 --out /tmp/buyer-intake-p1.png
```

3. Build a field map with the same schema as the state maps: field name, page, x, y, font size, max width, and type. Signature, initial, and date spots are separate boxes. Coordinates only. Do not paste form text into the map. See `docs/field-maps.md`.
4. Save the map somewhere under the repo, for example `state-packs/brokerage/maps/buyer-intake.yaml`.
5. Register the form in `config/brokerage-forms.yaml`:

```yaml
forms:
  buyer-intake:
    title: Buyer intake
    template: buyer-intake.pdf
    map: state-packs/brokerage/maps/buyer-intake.yaml
    side: brokerage
```

6. Add `buyer-intake` to the right step in `config/packages.yaml` as `required`, `conditional`, or `optional`.
7. Fill a sample with made-up data and look at the PDF. Adjust coordinates until the text sits on the blanks.
8. Tell the assistant the form exists. The next package for that step will include it according to `packages.yaml`.

If the private form has AcroForm fields, the filler uses those fields and a field map is optional. Still review the filled PDF.

Values for a brokerage form can be passed in the offer JSON:

```json
{
  "form_values": {
    "buyer-intake": {
      "buyer_name": "Alex Buyer"
    }
  }
}
```

Field names in that object must match the field map.
