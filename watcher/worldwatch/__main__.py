import argparse
import asyncio
import logging

from .env import load_dotenv

load_dotenv()


def main():
    p = argparse.ArgumentParser(prog="worldwatch", description="AI that watches public webcams.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="Run the API and the watcher together")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--no-watch", action="store_true", help="Serve the API only")
    w = sub.add_parser("watch", help="Run the watcher without the API")
    w.add_argument("--once", action="store_true", help="Run a single cycle and exit")
    sub.add_parser("cams", help="List configured cameras")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpx2", "open_clip", "open_clip.factory"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    if args.cmd == "serve":
        import uvicorn

        from .api import create_app

        uvicorn.run(create_app(watch=not args.no_watch), host=args.host, port=args.port,
                    timeout_graceful_shutdown=5)
    elif args.cmd == "watch":
        from .cams import load_cams
        from .engine import Engine

        engine = Engine(load_cams())
        asyncio.run(engine.cycle() if args.once else engine.run_forever())
    elif args.cmd == "cams":
        from .cams import load_cams

        for c in load_cams():
            print(f"{c.id:28} {c.kind:11} {c.country:3} {c.place}")


if __name__ == "__main__":
    main()
