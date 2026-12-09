"""Exercise the installed Python package and poll a UniFFI future in real asyncio."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import novelai_image_sdk as sdk


class Fixture(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.requests.append(("POST", self.path))
        self.send_error(405)

    def do_GET(self):
        self.server.requests.append(("GET", self.path))
        if self.path != "/user/data":
            self.send_error(404)
            return
        body = b'{"wheel_smoke":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


async def check():
    assert sdk.list_models(), "installed wheel returned an empty model catalog"
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.requests = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            client = sdk.NovelAiClient(
                sdk.Credentials(token="a" * 64, username=None, password=None),
                sdk.ClientOptions(image_base_url=url, account_base_url=url,
                                  legacy_image_base_url=url, timeout_secs=5,
                                  vibe_cache_entries=None),
            )
            data = await asyncio.wait_for(client.get_user_data(), timeout=10)
            assert json.loads(data) == {"wheel_smoke": "ok"}
            request = sdk.GenerationRequest(
                prompt="smoke", base_caption=None, model=None, action=None,
                negative_prompt=None, width=None, height=None, n_samples=None,
                steps=None, scale=None, sampler=None, seed=None, extra_noise_seed=None,
                noise_schedule=None, quality=None, uc_preset=None, cfg_rescale=None,
                image=None, mask=None, strength=None, noise=None, references=None,
                reference_information=None, estimate_only=None,
            )
            events = await asyncio.wait_for(client.collect_generation(request, 0), timeout=10)
            assert events == [], events
            assert server.requests == [("GET", "/user/data")], server.requests
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    asyncio.run(check())
