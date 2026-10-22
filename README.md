# DK Media RAW Preview Converter

Private, API-key-protected RAW-to-JPEG service for authorized DK Media preview requests.

- GET /health: deployment health check, no file access.
- POST /convert: multipart `file`, HTTP header `X-API-Key`, JPEG response.
- Supports common camera RAW extensions, including Sony ARW.
- Restricts files to 120 MB and generates previews up to 960x720.
- Processes uploaded files in an ephemeral temporary directory.
- The original RAW files remain in DK WordPress private storage; this service does not retain the upload.
- Set `CONVERTER_API_KEY` in Railway before using /convert.
- Do not send a RAW file or a converter token from a browser. WordPress must call the converter on the server side after checking access.
