# Map a new form

Every state, and many brokerages, use different blanks. Map each new form once.

1. Put the blank PDF in `templates/buyer/`, `templates/listing/`, or `templates/brokerage/`. Do not commit it.
2. Render each page with a grid:

```bash
python3 -m tc_agent grid templates/buyer/your-form.pdf --page 1 --out /tmp/your-form-p1.png
```

The grid is labeled in PDF points from the top-left corner.

3. Create a YAML field map. Record only coordinates, field names, types, and signature boxes. Do not copy the form's sentences into the map or into git.
4. Add the form to the state pack catalog or to `config/brokerage-forms.yaml`, including the template filename and the map path.
5. Add the form id to the right step in `config/packages.yaml`.
6. Fill a sample with fake data and render the page:

```bash
python3 -m tc_agent render path/to/filled.pdf --page 1 --out /tmp/filled-p1.png
```

7. Check that text sits on the blanks, checkboxes sit inside the boxes, and signature boxes cover the signature lines. Nudge coordinates and fill again.

The Mississippi maps in `state-packs/mississippi/buyer/maps/` were built this way. If your downloaded revision of a form moved a blank, remeasure that field. Do not assume an older map still fits.
