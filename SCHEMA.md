# Structured Output Schema

`hn-cli` uses a shared machine-readable envelope.

## Success

```yaml
ok: true
schema_version: "1"
data: ...
```

## Error

```yaml
ok: false
schema_version: "1"
error:
  code: not_found
  message: Item 123 not found
```

## Notes

- `--json` and `--yaml` both use the same envelope
- non-TTY stdout defaults to YAML
- list commands return:

```yaml
data:
  source: top
  count: 20
  items: [...]
```

- `search` / `latest` return:

```yaml
data:
  query: python
  page: 0
  hits_per_page: 20
  total_pages: 50
  total_hits: 12345
  items: [...]
```

- `item`, `comments`, and `user` return a single object under `data`

## Error Codes

- `not_found`
- `invalid_input`
- `network_error`
- `api_error`
