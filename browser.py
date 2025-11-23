import socket
import ssl
from diskcache import Cache
import gzip
import tkinter

WINDOW_HEIGHT = 720
SCROLL_STEP = 50
WINDOW_WIDTH = 1280
HSTEP, VSTEP = 13, 18


class Browser:
    def __init__(self):
        self.window_height = WINDOW_HEIGHT
        self.window_width = WINDOW_WIDTH
        self.window = tkinter.Tk()
        self.canvas = tkinter.Canvas(
            self.window, height=WINDOW_HEIGHT, width=WINDOW_WIDTH
        )
        self.scroll = 0
        self.content_height = 0
        self.window.bind("<Down>", self.scrolldown)
        self.window.bind("<Up>", self.scrollup)
        self.window.bind("<MouseWheel>", self.mouse_wheel)
        self.window.bind("<Button-4>", self.mouse_wheel)
        self.window.bind("<Button-5>", self.mouse_wheel)
        self.window.bind("<Configure>", self.resize)
        self.canvas.pack()

    def load(self, url):
        body = url.request()
        self.text = lex(body)
        self.load_display()
        self.draw()

    def load_display(self):
        self.display_list = self.layout(self.text)
        self.content_height = (
            0 if len(self.display_list) == 0 else self.display_list[-1][1]
        )

    def draw_scrollbar(self):
        scrollbar_size = int(
            (self.window_height / self.content_height) * self.window_height
        )
        if scrollbar_size < 10:
            scrollbar_size = 10
        scrollbar_y = int((self.scroll / self.content_height) * self.window_height)
        self.canvas.create_rectangle(
            self.window_width - HSTEP, 0, self.window_width, self.window_height
        )
        self.canvas.create_rectangle(
            self.window_width - HSTEP + 3,
            scrollbar_y + 2,
            self.window_width - 2,
            scrollbar_y + scrollbar_size - 2,
            fill="#000000",
        )

    def draw(self):
        self.canvas.delete("all")
        self.draw_scrollbar()
        for x, y, c in self.display_list:
            if y < self.scroll or y > self.scroll + self.window_height:
                continue
            self.canvas.create_text(x, y - self.scroll, text=c)

    def resize(self, e):
        print(e.height, e.width)
        self.window_height = e.height
        self.window_width = e.width
        self.canvas.pack(fill=tkinter.BOTH, expand=1)
        self.load_display()
        self.draw()

    def scrolldown(self, e):
        self.scroll += (
            SCROLL_STEP if self.scroll + SCROLL_STEP < self.content_height else 0
        )
        self.draw()

    def scrollup(self, e):
        self.scroll -= SCROLL_STEP
        self.scroll = 0 if self.scroll < 0 else self.scroll
        self.draw()

    def mouse_wheel(self, e):
        if e.num == 4 or e.delta < 0:
            self.scrollup(e)
        elif e.num == 5 or e.delta > 0:
            self.scrolldown(e)

    def layout(self, text):
        display_list = []
        cursor_x, cursor_y = HSTEP, VSTEP
        for c in text:
            display_list.append((cursor_x, cursor_y, c))
            if c == "\n":
                # cursor_y += int(VSTEP * 1.1)
                cursor_y += VSTEP
                cursor_x = HSTEP
            else:
                cursor_x += HSTEP
                if cursor_x > self.window_width - HSTEP - 5:
                    cursor_y += VSTEP
                    cursor_x = HSTEP
        return display_list


class URL:
    def __init__(self, url):
        self.sockets = {}
        self.redirects = 0
        self.cache = Cache("./")
        if url == "":
            url = "file://./index.html"

        if url.startswith("data"):
            self.scheme, url = url.split(":", 1)
            assert "," in url
            self.media_type, url = url.split(",", 1)
            self.is_base64 = self.media_type.endswith(";base64")
            self.media_type = self.media_type.removesuffix(";base64")
        elif url.startswith("view-source"):
            self.scheme, url = url.split(":", 1)
            self.subscheme, url = url.split("://", 1)
            self.port = 80 if self.subscheme == "http" else 443
        else:
            self.scheme, url = url.split("://", 1)

        assert self.scheme in ["http", "https", "file", "data", "view-source"]

        self.parse_url(url)

    def parse_url(self, url):
        if self.scheme == "http":
            self.port = 80
        elif self.scheme == "https":
            self.port = 443

        if self.scheme == "file" or self.scheme == "data":
            self.path = url
        elif self.scheme in ["http", "https", "view-source"]:
            if "/" not in url:
                url = url + "/"
            self.host, url = url.split("/", 1)
            if ":" in self.host:
                self.host, port = self.host.split(":", 1)
                self.port = int(port)
            self.path = "/" + url

    def request(self):
        view_source = False
        if self.scheme == "file":
            with open(self.path) as file:
                return file.read()
        elif self.scheme == "data":
            if self.is_base64:
                import base64

                return base64.b64decode(self.path).decode("utf-8")
            return self.path
        elif self.scheme == "view-source":
            self.scheme = self.subscheme
            view_source = True

        url = f"{self.scheme}://{self.host}{self.path}"
        cached = self.cache.get(url, None)
        content = ""
        if cached is not None:
            status = cached["status"]
            # print(f"cached {status}")
            match status:
                case [200, 404]:
                    content = cached["content"]
                case 301:
                    response_headers = cached["headers"]
                case _:
                    content = cached["content"]

        else:
            s = None
            sid = f"{self.host}:{self.port}"
            if self.sockets.get(sid, None) is not None:
                s = self.sockets[sid]
            else:
                s = socket.socket(
                    socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP
                )
                s.connect((self.host, self.port))
                if self.scheme == "https":
                    ctx = ssl.create_default_context()
                    s = ctx.wrap_socket(s, server_hostname=self.host)
                self.sockets[sid] = s

            request = f"GET {self.path} HTTP/1.1\r\n"
            request += f"Host: {self.host}\r\n"
            request += "Connection: keep-alive\r\n"
            request += "Accept-Encoding: gzip\r\n"
            request += "User-Agent: Browsy-1.0\r\n"
            request += "\r\n"

            s.send(request.encode("utf8"))
            response = s.makefile("rb")
            statusline = response.readline().decode("iso-8859-1")
            # print(statusline)
            version, status, explanation = statusline.split(" ", 2)
            status = int(status)
            response_headers = {}
            while True:
                line = response.readline()
                if line in [b"\r\n", b"\n", b""]:
                    break
                header, value = line.decode("iso-8859-1").strip().split(":", 1)
                response_headers[header.casefold()] = value.strip()

            cache_directives = response_headers.get("cache-control", "").split(",")
            no_store = False
            max_age = -1
            for cd in cache_directives:
                if cd.strip().startswith("max-age"):
                    max_age = int(cd.split("=")[1])
                else:
                    # cd.strip() == "no-store":
                    no_store = True
            # print(str(response_headers.items()), end="\n\n")

            content = b""
            if "transfer-encoding" in response_headers:
                assert response_headers["transfer-encoding"] == "chunked"
                while True:
                    size_line = response.readline().strip()
                    size = int(size_line, 16)
                    if size == 0:
                        response.readline()
                        break
                    content += response.read(size)
                    response.readline()

                content_length = len(content)
            else:
                content_length = int(response_headers.get("content-length", "0"))
                content = response.read(content_length)

            if content_length == 0 and status != 200:
                content = explanation
            else:
                encoding = response_headers.get("content-encoding", None)
                if encoding == "gzip":
                    content = gzip.decompress(content).decode("utf-8")
                else:
                    content = content.decode("utf-8", errors="replace")

            if status in [200, 301, 404] and not no_store:
                obj = {
                    "status": status,
                    "headers": response_headers,
                    "content": content,
                }
                self.cache.add(
                    url,
                    obj,
                    expire=max_age if max_age > 0 else None,
                )

        if status > 300 and status < 400:
            if self.redirects > 6:
                return "Too many redirects"
            self.redirects += 1
            assert "location" in response_headers
            url = response_headers.get("location", "")
            assert url != ""
            if url.startswith("/"):
                url = self.host + url
            else:
                self.scheme, url = url.split("://", 1)
            self.parse_url(url)
            return self.request()
        if view_source:
            return content.replace("<", "&lt;").replace(">", "&gt;")
        else:
            return content


def lex(body):
    text = ""
    in_tag = False
    in_entity = False
    entity_acc = ""
    for c in body:
        if c == "<":
            in_tag = True
        elif c == ">":
            in_tag = False
        elif c == "&":
            in_entity = True
        elif in_entity and c != ";":
            entity_acc += c
        elif in_entity and c == ";":
            in_entity = False
            text += "<" if entity_acc == "lt" else ">"
            entity_acc = ""
        elif not in_tag:
            text += c
    return text


if __name__ == "__main__":
    import sys

    Browser().load(URL(sys.argv[1]))
    tkinter.mainloop()
