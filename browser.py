import socket
import ssl
from diskcache import Cache
import gzip
import tkinter
import tkinter.font
import argparse

WINDOW_HEIGHT = 720
SCROLL_STEP = 50
WINDOW_WIDTH = 1280
HSTEP, VSTEP = 13, 18
LINESPACE_MULT = 1.2
PARAGRAPH_MULT = 1.25


class Browser:
    def __init__(self, is_rtl):
        self.is_rtl = is_rtl
        self.window_height = WINDOW_HEIGHT
        self.window_width = WINDOW_WIDTH
        self.window = tkinter.Tk()
        self.canvas = tkinter.Canvas(self.window, height=WINDOW_HEIGHT, width=WINDOW_WIDTH)
        self.scroll = 0
        self.content_height = 0
        self.image_cache = {}
        self.font = tkinter.font.Font()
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
        # if not self.once:
        # print(self.display_list)
        self.once = True
        self.content_height = 0 if len(self.display_list) == 0 else self.display_list[-1][1]

    def draw_scrollbar(self):
        scrollbar_size = int((self.window_height / self.content_height) * self.window_height)
        if scrollbar_size < 10:
            scrollbar_size = 10
        scrollbar_y = int((self.scroll / self.content_height) * self.window_height)
        self.canvas.create_rectangle(self.window_width - HSTEP, 0, self.window_width, self.window_height)
        self.canvas.create_rectangle(
            self.window_width - HSTEP + 3,
            scrollbar_y + 2,
            self.window_width - 2,
            scrollbar_y + scrollbar_size - 2,
            fill="#000000",
        )

    def draw(self):
        self.canvas.delete("all")
        if self.content_height >= self.window_height - VSTEP:
            self.draw_scrollbar()
        for x, y, w, e in self.display_list:
            if y < self.scroll or y > self.scroll + self.window_height:
                continue
            if e:
                img_path = f"res/openmoji/{w}.png"
                image = self.image_cache.get(img_path, None)
                if image is None:
                    image = tkinter.PhotoImage(
                        file=img_path,
                    )
                    self.image_cache[img_path] = image

                self.canvas.create_image(x, y, image=image, anchor="nw")
            else:
                self.canvas.create_text(x, y - self.scroll, text=w, anchor="nw")

    def resize(self, e):
        if hasattr(self.window, "_after_id"):
            self.window.after_cancel(self.window._after_id)
        self.window._after_id = self.window.after(150, lambda: self.resize_final(e))

    def resize_final(self, e):
        if e.height != self.window_height and e.width != self.window_width:
            self.window_height = e.height
            self.window_width = e.width
            self.canvas.pack(fill=tkinter.BOTH, expand=1)
            self.load_display()
            self.draw()

    def scrolldown(self, e):
        self.scroll += SCROLL_STEP if (self.scroll + self.window_height) < self.content_height else 0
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

    def layout2(self, text):
        #     cursor_x, cursor_y = HSTEP, VSTEP
        #     display_list = []
        #     emoji_started = False
        #     emoji_acc = []
        #     emoji_pos = (0, 0)
        #     last_type = 0
        #     for c in text:
        #         cp = ord(c)
        #         emoji_type = is_emoji(cp)
        #         if emoji_type:
        #             if not emoji_started:
        #                 emoji_pos = (cursor_x, cursor_y)
        #                 # print((emoji_pos[0], emoji_pos[1], emoji_acc))
        #                 # print((cursor_x, cursor_y, emoji_acc))
        #                 cursor_x += HSTEP
        #                 if cursor_x > self.window_width - HSTEP - 5:
        #                     cursor_y += VSTEP
        #                     cursor_x = HSTEP
        #             emoji_started = True
        #             match emoji_type:
        #                 case 1:
        #                     if len(emoji_acc) > 0 and last_type != 2:
        #                         display_list.append(
        #                             (emoji_pos[0], emoji_pos[1], "-".join(emoji_acc))
        #                         )
        #                         emoji_acc = [format(cp, "X")]
        #                         emoji_pos = (cursor_x, cursor_y)
        #                         cursor_x += HSTEP
        #                         if cursor_x > self.window_width - HSTEP - 5:
        #                             cursor_y += VSTEP
        #                             cursor_x = HSTEP
        #                     else:
        #                         emoji_acc.append(format(cp, "X"))
        #                     last_type = 1
        #                 case 2:
        #                     last_type = 2
        #                     emoji_acc.append(format(cp, "X"))
        #                 case 3:
        #                     last_type = 3
        #                     emoji_acc.append(format(cp, "X"))
        #                 case 4:
        #                     if last_type == 4:
        #                         emoji_acc.append(format(cp, "X"))
        #                         emoji_started = False
        #                         last_type = 0
        #                         display_list.append(
        #                             (emoji_pos[0], emoji_pos[1], "-".join(emoji_acc))
        #                         )
        #                         emoji_acc = []
        #                     else:
        #                         if len(emoji_acc) > 0:
        #                             display_list.append(
        #                                 (emoji_pos[0], emoji_pos[1], "-".join(emoji_acc))
        #                             )
        #                             emoji_pos = (cursor_x, cursor_y)
        #                             cursor_x += HSTEP
        #                             if cursor_x > self.window_width - HSTEP - 5:
        #                                 cursor_y += VSTEP
        #                                 cursor_x = HSTEP
        #                         last_type = 4
        #                         emoji_acc = [format(cp, "X")]
        #         else:
        #             if emoji_started:
        #                 emoji_started = False
        #                 display_list.append(
        #                     (emoji_pos[0], emoji_pos[1], "-".join(emoji_acc))
        #                 )
        #                 emoji_acc = []

        #             display_list.append((cursor_x, cursor_y, c))

        #             if c == "\n":
        #                 # cursor_y += int(VSTEP * 1.1)
        #                 cursor_y += VSTEP
        #                 cursor_x = HSTEP
        #             else:
        #                 cursor_x += HSTEP
        #                 if cursor_x > self.window_width - HSTEP - 5:
        #                     cursor_y += VSTEP
        #                     cursor_x = HSTEP
        #     if emoji_started:
        #         display_list.append((emoji_pos[0], emoji_pos[1], "-".join(emoji_acc)))

        #     return display_list
        pass

    def layout(self, text):
        cursor_x, cursor_y = HSTEP, VSTEP
        cursor = [HSTEP, VSTEP]
        display_list = []
        constants = {"sw": self.font.measure(" "), "ls": self.font.metrics("linespace")}
        for word in text.split():
            has_emoji = False
            for c in word:
                cp = ord(c)
                emoji_type = is_emoji(cp)
                # if not self.once:
                # print(f"{c} {emoji_type}, ", end="")
                if emoji_type != 0:
                    has_emoji = True
                    break

            if has_emoji:
                cursor = [cursor_x, cursor_y]
                self.handle_emoji_word(word, cursor, display_list, self.font, constants)
                cursor_x = cursor[0] + constants["sw"]
                cursor_y = cursor[1]

                print(word, display_list[-3:-1])
            else:
                w = self.font.measure(word)

                # if c == "\n":
                #     # cursor_y += int(VSTEP * 1.1)
                #     cursor_y += constants["ls"] * PARAGRAPH_MULT
                #     cursor_x = HSTEP
                # else:
                if cursor_x + w > self.window_width - HSTEP - 5:
                    cursor_y += constants["ls"] * LINESPACE_MULT
                    cursor_x = HSTEP
                display_list.append((cursor_x, cursor_y, word, False))
                cursor_x += w + constants["sw"]

        return display_list

    def handle_emoji_word(self, word: str, cursor: list, display_list: list, font: tkinter.font.Font, constants: dict):
        emoji_started = False
        emoji_acc = []
        emoji_pos = (0, 0)
        last_type = 0
        for c in word:
            cp = ord(c)
            emoji_type = is_emoji(cp)
            if emoji_type:
                if not emoji_started:
                    emoji_pos = (cursor[0], cursor[1])
                    cursor[0] += HSTEP
                    if cursor[0] > self.window_width - HSTEP - 5:
                        cursor[1] += constants["ls"] * LINESPACE_MULT
                        cursor[0] = HSTEP
                emoji_started = True
                match emoji_type:
                    case 1:
                        if len(emoji_acc) > 0 and last_type != 2:
                            display_list.append((emoji_pos[0], emoji_pos[1], "-".join(emoji_acc), True))
                            emoji_acc = [format(cp, "X")]
                            emoji_pos = (cursor[0], cursor[1])
                            cursor[0] += HSTEP
                            if cursor[0] > self.window_width - HSTEP - 5:
                                cursor[1] += constants["ls"] * LINESPACE_MULT
                                cursor[0] = HSTEP
                        else:
                            emoji_acc.append(format(cp, "X"))
                        last_type = 1
                    case 2:
                        last_type = 2
                        emoji_acc.append(format(cp, "X"))
                    case 3:
                        last_type = 3
                        emoji_acc.append(format(cp, "X"))
                    case 4:
                        if last_type == 4 and not (emoji_acc[0] == "1F1E6" and cp == 0x1F1E6):
                            emoji_acc.append(format(cp, "X"))
                            emoji_started = False
                            last_type = 0
                            display_list.append((emoji_pos[0], emoji_pos[1], "-".join(emoji_acc), True))
                            emoji_acc = []
                        else:
                            if len(emoji_acc) > 0:
                                display_list.append(
                                    (
                                        emoji_pos[0],
                                        emoji_pos[1],
                                        "-".join(emoji_acc),
                                        True,
                                    )
                                )
                                emoji_pos = (cursor[0], cursor[1])
                                cursor[0] += HSTEP
                                if cursor[0] > self.window_width - HSTEP - 5:
                                    cursor[1] += constants["ls"] * LINESPACE_MULT
                                    cursor[0] = HSTEP
                            last_type = 4
                            emoji_acc = [format(cp, "X")]
            else:
                if emoji_started:
                    emoji_started = False
                    display_list.append((emoji_pos[0], emoji_pos[1], "-".join(emoji_acc), True))
                    emoji_acc = []

                display_list.append((cursor[0], cursor[1], c, False))

                if c == "\n":
                    # cursor_y += int(VSTEP * 1.1)
                    cursor[1] += constants["ls"] * PARAGRAPH_MULT
                    cursor[0] = HSTEP
                else:
                    cursor[0] += font.measure(c)
                    if cursor[0] > self.window_width - HSTEP - 5:
                        cursor[1] += constants["ls"] * LINESPACE_MULT
                        cursor[0] = HSTEP
        if emoji_started:
            display_list.append((emoji_pos[0], emoji_pos[1], "-".join(emoji_acc), True))


def is_emoji(cp: int):
    """
    ### Returns if the character value is an emoji\n
    0 - not emoji\n
    1 - normal emoji\n
    2 - ZWJ (zero-width joiner)\n
    3 - skin tone/variation modifiers and tags\n
    4 - regional indicator symbols
    """
    if cp == 0x200D:
        return 2

    if cp == 0xFE0F or (0x1F3FB <= cp <= 0x1F3FF):
        return 3

    if cp == 0x20E3:
        return 3

    if 0xE0020 <= cp <= 0xE007F:
        return 3

    if 0x1F1E6 <= cp <= 0x1F1FF:
        return 4

    if (
        0x1F600 <= cp <= 0x1F64F
        or 0x1F300 <= cp <= 0x1F5FF
        or 0x1F680 <= cp <= 0x1F6FF
        or 0x1F900 <= cp <= 0x1F9FF
        or 0x2600 <= cp <= 0x26FF
        or 0x2700 <= cp <= 0x27BF
    ):
        return 1

    return 0


class URL:
    def __init__(self, url):
        self.sockets = {}
        self.redirects = 0
        self.cache = Cache("./")
        if url == "":
            url = "file://./index.html"

        try:
            if url.startswith("data"):
                self.scheme, url = url.split(":", 1)
                if "," not in url:
                    self.about_blank()
                    return
                self.media_type, url = url.split(",", 1)
                self.is_base64 = self.media_type.endswith(";base64")
                self.media_type = self.media_type.removesuffix(";base64")
            elif url.startswith("view-source"):
                self.scheme, url = url.split(":", 1)
                self.subscheme, url = url.split("://", 1)
                self.port = 80 if self.subscheme == "http" else 443
            else:
                self.scheme, url = url.split("://", 1)

            if self.scheme not in ["http", "https", "file", "data", "view-source"]:
                self.about_blank()
                return

            self.parse_url(url)
        except Exception:
            self.about_blank()
            return

    def about_blank(self):
        self.scheme = "about"
        self.host = "blank"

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
        try:
            if self.scheme == "about" and self.host == "blank":
                return ""
            elif self.scheme == "file":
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
            if self.scheme == "" or self.host == "" or self.path == "":
                return ""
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
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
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
        except Exception:
            return ""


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


def parse_args():
    parser = argparse.ArgumentParser(
        description="Browsy browser.",
        epilog='Example: python browser.py "https://www.example.org"',
    )

    parser.add_argument("url", help="URL to visit")

    parser.add_argument("-r", "--rtl", help="RTL text rendering", action="store_true")

    args = parser.parse_args()
    return args.url, args.rtl


if __name__ == "__main__":
    url, is_rtl = parse_args()
    Browser(is_rtl).load(URL(url))
    tkinter.mainloop()
