# Field maps

A field map tells the filler where to write on a flat PDF. Maps contain coordinates only. They do not contain form text.

## Coordinate system

- Units are PDF points. A US Letter page is 612 by 792.
- Origin is the top-left corner of the page.
- Pages are numbered from 1.
- For text, date, and money fields, `(x, y)` is the text baseline. Place `y` about 2 points above the underline.
- For checkboxes, `(x, y)` is the top-left of the box.
- Signature boxes use top-left `(x, y)` plus width `w` and height `h`.

## Schema

```yaml
form_id: sample-form
pages: 1
page_width: 612
page_height: 792
origin: top-left
units: pt
fields:
  buyer_name:
    page: 1
    x: 120
    y: 155
    font_size: 9
    max_width: 400
    type: text
    required: true
  inspections:
    page: 1
    x: 54
    y: 200
    type: checkbox
    checkbox_size: 9
    required: false
signatures:
  - id: buyer_signature
    role: Buyer
    kind: signature
    page: 1
    x: 90
    y: 640
    w: 200
    h: 18
    required: true
    when: send
```

Field types: `text`, `date`, `money`, `checkbox`, `multiline`.

Signature kinds: `signature`, `initial`, `date`.

`when: send` means the spot is collected in DocuSign on this send. `when: later` means the spot belongs to a later signer, such as the seller's acceptance, and is listed on the checklist but not sent yet. A spot may include `anchor` text instead of relying only on coordinates.

If text is wider than `max_width`, the filler shrinks the font down to 6 points, then shortens the text.

## AcroForm PDFs

If the PDF already has fillable fields, the filler writes those fields by name and does not use the overlay map. Still review the result. Signature placement for e-sign still comes from the map when one exists.
