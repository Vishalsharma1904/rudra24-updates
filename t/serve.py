import http.server,ssl
class H(http.server.SimpleHTTPRequestHandler):
    protocol_version='HTTP/1.0'
s=http.server.ThreadingHTTPServer(('0.0.0.0',8443),H); c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain('/tmp/tls.pem','/tmp/tls.key'); s.socket=c.wrap_socket(s.socket,server_side=True); s.serve_forever()
