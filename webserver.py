import socket
import io
import sys
from wsgiref.headers import Headers

class WSGIServer:
    def __init__(self, host="127.0.0.1", port=8000, app=None):
    	#sever will listen on server:port
        self.host = host
        self.port = port
        self.app = app#wsgi compatible application

    def serve_forever(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)#create tcp socket
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)#allow reuse after crash
        sock.bind((self.host, self.port))#bind host to port
        sock.listen(5)#backlog of 5 connections
        print(f"Serving on http://{self.host}:{self.port}")
        while True:#infinte llop to keep server alive
            client, addr = sock.accept()#accept new clients
            self.handle_client(client)#handle http request

    def handle_client(self, client):
        request = client.recv(4096).decode("utf-8")#read upto 4kb request
        if not request:
            client.close()
            return

        #extract first line of http request
        request_line = request.splitlines()[0]
        parts = request_line.split()
        if len(parts) < 3:
            client.close()
            return
        method, full_path, protocol = parts#unpack http method,path and protocol

        #split path and query string if present
        if "?" in full_path:
            path, query = full_path.split("?", 1)
        else:
            path, query = full_path, ""

        #build WSGI environ dictionary
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "SCRIPT_NAME": "",
            "SERVER_NAME": self.host,
            "SERVER_PORT": str(self.port),
            "SERVER_PROTOCOL": protocol,
            "CONTENT_TYPE": "text/plain",
            "CONTENT_LENGTH": "0",
	    #required keys
            "wsgi.version": (1, 0),
            "wsgi.input": io.BytesIO(request.encode("utf-8")),
            "wsgi.errors": sys.stderr,
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
            "wsgi.url_scheme": "http",
        }

        headers_set = [] #store status ,body
        body = []#store body

        def start_response(status, response_headers, exc_info=None):
            headers_set[:] = [status, Headers(response_headers)]
            return body.append#applicationn writes the body into this list
	#call the WSGI app with environ+start_response
        result = self.app(environ, start_response)

        #build raw http response
        status, headers = headers_set
        response = f"HTTP/1.1 {status}\r\n"
        for h, v in headers.items():#add headers
            response += f"{h}: {v}\r\n"
        response += "\r\n"#blank line between header and body

        #send body from app
        for data in result:
            if isinstance(data, bytes):
                client.sendall(response.encode("utf-8") + data)#seend header+body
            else:
                client.sendall(response.encode("utf-8") + data.encode("utf-8"))
            response = ""  #only send headers once

        client.close()#close connection


if __name__ == "__main__":
    mode = "django"   #or "flask"

    if mode == "flask":
        from flask import Flask
        app = Flask(__name__)

        @app.route("/")
        def hello():
            return "Flask implementation."

        wsgi_app = app.wsgi_app

    elif mode == "django":
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "mydjangoapp"))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mydjangoapp.settings")

        from django.core.wsgi import get_wsgi_application
        wsgi_app = get_wsgi_application()

    server = WSGIServer(app=wsgi_app)
    server.serve_forever()

