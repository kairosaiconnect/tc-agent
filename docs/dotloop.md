# Dotloop

Dotloop is optional compliance storage. It is not the signature platform for this pack.

The Dotloop API cannot place signature fields on a PDF. Signatures are collected in DocuSeal or DocuSign. After the signed PDF is saved in `transactions/<address>/signed/`, you can forward that PDF to the loop email recorded in `config/brokerage.yaml` and `BROKERAGE_RULES.md`.

Do this only after the agent asks for it. Do not upload blank forms or unsigned drafts to the loop unless the brokerage rules say to.

The setup interview asks for the loop email. If the brokerage uses a broker email or another compliance inbox instead, record that destination and skip Dotloop.
