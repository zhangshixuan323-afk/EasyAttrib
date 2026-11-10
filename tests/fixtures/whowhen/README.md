# Who&When reference fixture

`utils.py.txt` contains the unmodified upstream Python source used as test data.
The `.txt` suffix distinguishes this checksum-pinned reference from maintained
project code. Tests parse its AST and replace transport and file access with
offline stubs.

- Upstream commit: `1bcbbd96ba563400cededae6189833b8ea59dcae`
- SHA256: `4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe`
- License: [Who&When MIT license](../../../licenses/WhoWhen-MIT.txt)

Keep the original bytes and the `.gitattributes` binary override intact.
`tools/extract_whowhen_prompts.py` derives prompt values from this fixture.
