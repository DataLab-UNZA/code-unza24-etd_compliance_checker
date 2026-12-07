# Deployment (session 07)

Target: https://datalab.unza.zm/apps/etd-compliance/ on the DataLab server, same pattern as
/apps/road-condition/: nginx serves the Next.js static export at `/apps/etd-compliance/` and
proxies `/apps/etd-compliance/api/` to uvicorn on localhost; one systemd worker processes the
SQLite job queue; uploads and page renders are deleted after 24 hours.
