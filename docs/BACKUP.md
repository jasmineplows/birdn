# Backups

## Netlify Forms

```
NETLIFY_AUTH_TOKEN=... node scripts/backup-forms.mjs [output-directory]
```

Only GET requests are made. Each run writes one new file,
`forms-<UTC timestamp>-<suffix>.json`, and prints its path and counts.
Nothing is written if any step fails.

| Variable | Purpose |
| --- | --- |
| `NETLIFY_AUTH_TOKEN` | Required. Netlify personal access token. |
| `NETLIFY_SITE_ID` | Optional. Overrides the site lookup. |
| `BACKUP_DIR` | Optional output directory. The positional argument wins. Default: `backups/`. |

The site is `NETLIFY_SITE_ID`, then `siteId` in `.netlify/state.json`, then the
site named `birdn` found through the API.

### Format

`{ createdAt, siteId, forms: [{ id, name, submission_count, counts: { verified, spam }, verified, spam }] }`

`verified` and `spam` hold the full submission objects. Netlify's
`submission_count` counts verified submissions only.

### Recovery

The file is plain JSON. Inspect it with `jq` or any editor, then re-enter or
import the submissions you need by hand; there is no automatic restore.

### Keeping backups safe

Backups contain personal data. Directories are created with mode 0700 and files
with 0600. `/backups/` is gitignored. Store backups outside public repos and
outside any published site directory.
