# Day 2 sources

The sync_data helper and the file replacement and mount guard designs in src/yci/storage.py come from /Users/admin/code/vipul/model-vault/vault.py, main at ae6c598 with local edits. Source SHA-256 was 6bca0d2e42b7bd72a68babaa1d3a04ab9f63860430dcc7648fbcf536f5b9f854. See [MIT license](model-vault-LICENSE). Adaptations include unique temporary files, project marker, volume UUID and read-back verification.

Discovery uses the public API request tested during pilot verification. It uses the Python standard library to keep the credential in the request header and exclude application startup, logging and database dependencies from the older PythonProject service.
