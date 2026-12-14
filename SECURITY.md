# Security

`.draft` files come from outside the programs that open them. The specification treats every file
as untrusted (§19): it bounds every size before data is expanded, refuses unsafe entry names, and
has no active content and no external references.

## Reporting a problem

If you find a way a conforming reader could be made to crash, run out of memory, write outside its
folder, or open a file silently wrong — in the specification, the schemas or the Python reference
implementation — please report it privately with **Security → Report a vulnerability** in this
repository. Do not open a public issue.

You will get an answer within seven days. Fixes to the specification are published as errata and,
where they change a rule, with a conformance case that tests them.
