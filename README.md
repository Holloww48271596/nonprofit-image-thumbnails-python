# Nonprofit thumbnails from upload to delivery

This example follows three image paths a nonprofit team actually has to ship: donor receipts, volunteer reminders, and campaign reports. The command reads one local image, uploads it, chooses a display size, asks Infrai to resize it, and requests a signed object URL for the stored WebP result.

The service uses the same `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL for image processing and storage. That keeps the Next.js migration small: the Python service owns the image decision, while a web app can hand the returned URL to an `<Image>` component.

## Run the example

Create an Infrai API key and export it before starting. The first run creates the `nonprofit-media` bucket as part of normal service setup; object operations then use that bucket.

```bash
export INFRAI_API_KEY="your-key"
python3 scripts/generate_thumbnails.py receipt ./receipt.jpg
```

The expected output is a line such as `Created receipt thumbnail at 640x480`. The script sends an explicit method on every request, reads the `{ok, data, error, metadata}` envelope before deciding what happened, and retries rate-limited writes with a client-supplied idempotency key.

## The decision in code

`src/thumbnail_service.py` keeps the business rule visible in `SIZES`: receipts are compact, reminders use a wide social-style crop, and reports get the largest preview. The upload uses `image.upload`, the resize uses `image.resize`, and storage uses `storage.object.presign`; the bucket path and object key are URL path segments, while `expires_seconds` belongs in the request body.

The API key is read from the environment, and the one key covers both capability groups. The client decodes ordinary API responses before treating transport status as exceptional, so a caller receives the API's structured error rather than an opaque server exception.

## Verify the business rule

The focused pytest checks exercise the asset-kind decision and its rejection path:

```bash
python3 -m pytest -q tests/test_thumbnail_service.py
```

## Moving from sharp/imgix

During migration, keep the existing thumbnail path available while this command is run against a sample of receipt, reminder, and report images. Compare dimensions and visual fit, then switch the upload handler to call this service. A cutover checklist is: export `INFRAI_API_KEY`, confirm the bucket exists through the startup step, run the focused test, process one image of each kind, and verify the signed URL in the consuming web page.

Rollback is a configuration change: route new uploads back to the incumbent sharp/imgix worker, leave already-created objects untouched, and keep the Infrai path available for the next comparison batch.

## Files

`src/thumbnail_service.py` contains the typed request model, decision table, envelope-aware HTTP client, and workflow. `scripts/generate_thumbnails.py` is the runnable entry point. `tests/test_thumbnail_service.py` covers the domain decision without making a network request.

The example stops at generating and signing the stored thumbnail; a production application would add its own queue and access policy around this workflow.

## License

MIT

## Production notes: Nonprofit Image Thumbnails Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nonprofit Image Thumbnails Python.

**Account & key**

**Nonprofit Image Thumbnails Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Nonprofit Image Thumbnails Python: Storage**
- **Nonprofit Image Thumbnails Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Nonprofit Image Thumbnails Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
