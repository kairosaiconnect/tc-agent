# Customize this pack for your brokerage

Each brokerage should keep its own copy, because required forms, private forms, compliance steps, and signing paths differ. The assistant can make that copy if the realtor asks.

## Files the assistant always reads

| File | What you change |
| --- | --- |
| `BROKERAGE_RULES.md` | Plain-language rules for this office: signing path, compliance destination, approval rules, preferences. |
| `config/brokerage.yaml` | Agent and brokerage identity, state, signing path, compliance destination. |
| `config/packages.yaml` | Which forms belong to each transaction step, and whether each form is required, conditional, or optional. |
| `config/brokerage-forms.yaml` | Private brokerage forms and the path to each field map. |

`config/packages.mississippi.default.yaml` is the starter list. `config/packages.yaml` is the working copy. Edit the working copy.

## Setup interview

On first run, `setup_complete` in `config/brokerage.yaml` is false. The assistant follows the full first-run setup in `SKILL.md`. During the interview it asks, skipping questions that do not apply and allowing optional items to be skipped:

- state and brokerage
- agent name, license, phone, and email
- required, conditional, and optional forms for each step
- private brokerage forms
- where signed files go for the broker or Dotloop
- signing path: `docusign`, `dotloop`, or `docusign + dotloop compliance upload`
- CRM provider: local JSON or Notion
- email provider: skip for now, use my Gmail, use my email account, or AgentMail
- preferences such as earnest-money holder and offer expiration

Answers are written into the config and `BROKERAGE_RULES.md`. Rerun the interview anytime, or edit the files directly.

```bash
python3 -m tc_agent apply-setup path/to/answers.json
```

After `apply-setup`, still update `config/packages.yaml` if the interview changed which forms belong in a step. The command copies the Mississippi default only when `packages.yaml` is missing. It does not overwrite a package list you already edited.

## Package rules

A step looks like this:

```yaml
initial_offer:
  label: Initial offer
  forms:
    - id: f1-contract
      requirement: required
    - id: f10-dual-agency
      requirement: conditional
      condition_key: dual_agency
      condition: Dual agency
    - id: blank-addendum
      requirement: optional
```

- `required` forms are always included for that step.
- `conditional` forms are included only after you confirm the condition. The assistant must ask before filling.
- `optional` forms are included only when you ask for them.

The ten Mississippi buyer forms in this pack are the commonly used buyer-side forms. They are not a single offer package.

## Other states

Mississippi maps do not apply to another state. Download that state's blanks, build new field maps, write a new `state-packs/<state>/buyer/pack.yaml`, and point `config/brokerage.yaml` at that state. See `docs/mapping-new-forms.md`.
