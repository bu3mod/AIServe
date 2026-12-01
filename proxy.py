# proxy.py
import sys
import time
import json
import urllib.request
import urllib.parse
import argparse
from http.server import HTTPServer, BaseHTTPRequestHandler

# Usage:
# Worker (on Ollama machine):
# python proxy.py --mode worker --url <GAS_WEBAPP_URL>
#
# Client (on Pi/OpenCode):
# python proxy.py --mode client --url <GAS_WEBAPP_URL>
# Then use http://127.0.0.1:8000 to send requests to local proxy

def gas_request(url, method="GET", payload=None):
    req = urllib.request.Request(url, method=method)
    if payload:
        if isinstance(payload, dict):
            data = json.dumps(payload).encode('utf-8')
        elif isinstance(payload, str):
            data = payload.encode('utf-8')
        else:
            data = payload
        req.add_header('Content-Type', 'application/json')
        req.data = data
    
    try:
        with urllib.request.urlopen(req) as res:
            return res.read().decode('utf-8')
    except Exception as e:
        return f'{{"error": "{str(e)}"}}'

class ClientHandler(BaseHTTPRequestHandler):
    gas_url = ""

    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length).decode('utf-8')
        
        # 1. Enqueue to GAS
        enqueue_url = f"{self.gas_url}?mode=enqueue"
        resp = gas_request(enqueue_url, method="POST", payload=post_data)
        try:
            job_id = json.loads(resp)['id']
        except:
            self.send_error(500, f"Enqueue failed: {resp}")
            return

        # 2. Poll GAS for result
        final_result = None
        while True:
            time.sleep(2)
            poll_url = f"{self.gas_url}?mode=poll_result&id={job_id}"
            result_resp = gas_request(poll_url)
            try:
                # If it's a JSON response from GAS (like {"status":"pending"})
                data = json.loads(result_resp)
                if data.get("status") == "pending":
                    continue
                else:
                    # It's a JSON result (the Ollama result)
                    final_result = result_resp
                    break
            except json.JSONDecodeError:
                # It's the raw text/JSON result from Ollama
                final_result = result_resp
                break
        
        if final_result:
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(final_result.encode('utf-8'))

def run_client(gas_url):
    server_address = ('127.0.0.1', 8000)
    ClientHandler.gas_url = gas_url
    httpd = HTTPServer(server_address, ClientHandler)
    print(f"Client Proxy running on http://127.0.0.1:8000")
    httpd.serve_forever()

def run_worker(gas_url):
    print(f"Worker started. Polling GAS: {gas_url}")
    ollama_url = "http://localhost:11434/api/generate"
    while True:
        poll_url = f"{gas_url}?mode=poll_job"
        resp = gas_request(poll_url)
        try:
            job = json.loads(resp)
            if "error" in job:
                time.sleep(2)
                continue
            
            job_id = job['id']
            payload = job['payload']
            print(f"Processing job {job_id}...")

            # Execute Ollama
            # Note: payload should be a JSON string (e.g. {"model":"...", "prompt":"...", "stream":false})
            ollama_resp = gas_request(ollama_url, method="POST", payload=payload)
            
            # Complete job in GAS
            complete_url = f"{gas_url}?mode=complete&id={job_id}"
            gas_request(complete_url, method="POST", payload=ollama_resp)
            print(f"Job {job_id} completed.")

        except Exception as e:
            print(f"Worker error: {e}")
            time.sleep(2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["client", "worker"], required=True)
    parser.add_argument("--url", required=True, help="GAS Web App URL")
    args = parser.parse_args()

    if args.mode == "client":
        run_client(args.url)
    else:
        run_worker(args.url)
