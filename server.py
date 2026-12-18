"""ani-api — always-on server entrypoint (Wispbyte / any small VPS).

Serves the same WSGI `app` from main.py over plain HTTP. Vercel ignores
this file and keeps loading `app` from main.py directly.

Port: $PORT, else $SERVER_PORT (Pterodactyl-style panels like Wispbyte
inject the allocated port as SERVER_PORT), else 8000. Host: $HOST or
0.0.0.0 (must bind all interfaces so the panel's port mapping reaches us).

Stdlib only, threaded: a slow provider call must not block /api/health.
Light enough for a 512 MB free tier.
"""
import os

from main import app


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT") or os.environ.get("SERVER_PORT") or 8000)
    print(f"ani-api listening on http://{host}:{port}", flush=True)
    try:
        # waitress: proper HTTP/1.1. The stdlib wsgiref server truncated
        # large JSON answers behind the panel proxy (IncompleteRead).
        from waitress import serve
        serve(app, host=host, port=port, threads=8)
    except ImportError:
        from socketserver import ThreadingMixIn
        from wsgiref.simple_server import WSGIServer, make_server

        class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
            daemon_threads = True

        with make_server(host, port, app,
                         server_class=ThreadingWSGIServer) as httpd:
            httpd.serve_forever()


if __name__ == "__main__":
    main()
