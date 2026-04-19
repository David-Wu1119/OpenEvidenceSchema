# Example bundle

A real example bundle should be generated from a running CloudTune instance:

```bash
curl -H "Authorization: Bearer <token>" \
  "https://api-cloudtune.cloudtune.org/v1/evidence/export?project_id=<project-id>&model_id=<model-id>&framework=naic_ai_bulletin" \
  -o evidence-export.json
```

Then validate `evidence-export.json` against `schemas/open-evidence-schema-v0.json`.
