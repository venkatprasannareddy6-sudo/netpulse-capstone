# NetPulse

A React dashboard for the NetPulse device inventory.

## Development

Start the NetPulse FastAPI server at `http://127.0.0.1:8000`, then run:

```sh
npm install
npm run dev
```

Vite proxies `/api/devices` to the FastAPI `/devices` endpoint. For production, configure your web server to proxy `/api` to the API while removing the `/api` prefix.

Run `npm run build` to type-check and build the dashboard.